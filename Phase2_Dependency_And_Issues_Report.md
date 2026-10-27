# SWAPD451 – Phase 2: Dependency, Environment & Issue Analysis Report

**System under study:** CTFd v3.8.6 (upstream `master`, commit `738f1de`, 25 Oct 2026)
**Audit environment:** Windows 11, CPython 3.11.17 virtual environment (`venv`), packages installed from the project's `requirements.txt`
**Tools used:** `pip list --outdated`, `pip-audit` (PyPI/OSV advisory database), `pipdeptree`, `pip check`, GitHub REST API (issue search)

---

## 1. Dependency and Environment Review

### 1.1 Python Version & Environment Setup

CTFd pins its interpreter in three places, all of which point at **Python 3.11 only**:

| Location                                                                     | Value                       |
| ---------------------------------------------------------------------------- | --------------------------- |
| `.python-version`                                                            | `3.11`                      |
| `pyproject.toml` → `requires-python`                                         | `>=3.11,<3.12`              |
| `Dockerfile` (build + release stages)                                        | `python:3.11-slim-bookworm` |
| CI matrices (`.github/workflows/{sqlite,mysql,mysql8,mariadb,postgres}.yml`) | `['3.11']`                  |

The upper bound `<3.12` is a hard ceiling, not a recommendation: it exists because the codebase still depends on the `distutils` package, which was deprecated by PEP 632 and **removed from the standard library in Python 3.12**. Our audit found two direct call sites (one more than identified in Phase 1):

| File                 | Import                                        | Usage                                                                                                           |
| -------------------- | --------------------------------------------- | --------------------------------------------------------------------------------------------------------------- |
| `CTFd/__init__.py:6` | `from distutils.version import StrictVersion` | Line 305 compares the stored DB version against `__version__` to decide whether migrations must run at startup. |
| `CTFd/config.py:4`   | `from distutils.util import strtobool`        | Lines 34, 45, 60 parse boolean values from `config.ini` / environment variables.                                |

**Empirical finding – the app only works today by accident.** Inside our 3.11 venv, `import distutils` resolved to `venv\Lib\site-packages\setuptools\_distutils\__init__.py`, i.e. the copy _vendored by setuptools_, not the standard library. `setuptools` is not a declared CTFd dependency; it is pulled in transitively by `zope.event` / `zope.interface` (via `gevent`). Running the same import on a clean Python 3.13 interpreter fails immediately:

```
ModuleNotFoundError: No module named 'distutils'
```

Because `config.py` is imported before anything else, this failure would prevent CTFd from starting at all on Python ≥ 3.12 if setuptools ever stops shipping the shim.

**Migration challenges for Python 3.12+:**

1. **Own code:** `StrictVersion` must be replaced by `packaging.version.Version` (note: `StrictVersion` rejects PEP 440 strings such as `3.8.6.post1`, so behaviour differs slightly), and `strtobool` must be reimplemented locally (it is a ~10-line function).
2. **Third-party code:** running `python -W default -c "import CTFd"` showed that **`marshmallow 2.20.2` and `flask-marshmallow 0.10.1` also use `distutils.LooseVersion`** at import time. Fixing CTFd's own imports is therefore _not sufficient_; both libraries must be upgraded, which is a breaking API change (marshmallow 2 → 3+ changed `load()`/`dump()` return types and validation semantics).
3. **Removed modules in 3.13:** `passlib 1.7.4` (used in `CTFd/utils/crypto/__init__.py` for password hashing) relies on the `crypt` module removed in Python 3.13 (see upstream PR #3010).
4. **Toolchain:** Dockerfile, five CI workflows, `.python-version`, `pyproject.toml` and `uv.lock` must all be changed together.

### 1.2 Dependency Audit Results (`pip list --outdated`)

`pip list --outdated` reported **58 outdated packages** out of roughly 70 installed from `requirements.txt`. The packages most relevant to maintainability are summarised below.

| Package                    | Current (pinned) | Latest                 | Gap      | Role in CTFd             |
| -------------------------- | ---------------- | ---------------------- | -------- | ------------------------ |
| **Flask**                  | 2.1.3            | 3.1.3                  | 1 major  | Core web framework       |
| **Werkzeug**               | 2.2.3            | 3.1.9                  | 1 major  | WSGI toolkit under Flask |
| **SQLAlchemy**             | 1.4.54           | 2.1.6                  | 1 major  | ORM / all models         |
| **Flask-SQLAlchemy**       | 2.5.1            | 3.1.1                  | 1 major  | Flask ↔ ORM integration  |
| **Flask-Migrate**          | 2.5.3            | 4.1.0                  | 2 majors | Alembic DB migrations    |
| **Flask-Script**           | 2.0.6            | 2.0.6 (abandoned 2017) | n/a      | **Unused** – see §1.3    |
| **marshmallow**            | 2.20.2           | 4.3.1                  | 2 majors | API (de)serialisation    |
| **marshmallow-sqlalchemy** | 0.17.0           | 1.6.0                  | 1 major  | Model schemas            |
| **flask-marshmallow**      | 0.10.1           | 1.5.0                  | 1 major  | Flask integration        |
| **pydantic**               | 1.6.2            | 2.14.1                 | 1 major  | API request validation   |
| **WTForms**                | 2.3.1            | 3.3.1                  | 1 major  | HTML forms               |
| **Flask-Babel**            | 2.0.0            | 4.0.0                  | 2 majors | i18n                     |
| **python-dotenv**          | 0.13.0           | 1.2.4                  | 1 major  | `.env` loading           |
| **redis**                  | 4.5.5            | 8.1.0                  | 4 majors | Cache backend client     |
| **dataset**                | 1.6.2            | 2.0.0                  | 1 major  | Import/export            |
| **cryptography**           | 45.0.6           | 50.0.2                 | 5 majors | TLS / PyMySQL RSA        |
| **boto3**                  | 1.35.27          | 1.43.118               | minor    | S3 uploads               |
| **gunicorn**               | 23.0.0           | 26.2.0                 | 3 majors | Production server        |
| **urllib3**                | 2.6.0            | 2.8.0                  | minor    | HTTP (transitive)        |
| **requests**               | 2.32.4           | 2.34.2                 | minor    | HTTP client              |

`pip check` reported _"No broken requirements found"_, so the pin set is internally consistent – but only because everything is frozen together at old versions.

### 1.3 Vulnerabilities & Deprecated APIs

**`pip-audit -r requirements.txt` found 49 vulnerability records in 9 packages**, which deduplicate to **28 unique advisories**:

| Package           | Pinned | Unique advisories | Minimum safe version | Notable advisories                                                                                              |
| ----------------- | ------ | ----------------- | -------------------- | --------------------------------------------------------------------------------------------------------------- |
| **Werkzeug**      | 2.2.3  | 9                 | **3.1.9**            | PYSEC-2023-221 (multipart parser DoS), PYSEC-2026-2320 / GHSA-29vq-49wr-vm6x (`safe_join` Windows device names) |
| **cryptography**  | 45.0.6 | 7                 | 50.0.0               | PYSEC-2026-35/36, -2141, -3552/3553/3554, GHSA-537c-gmf6-5ccf                                                   |
| **urllib3**       | 2.6.0  | 5                 | 2.8.0                | PYSEC-2026-141/142, -1996, -4175, -4177                                                                         |
| **Flask**         | 2.1.3  | 2                 | **3.1.3**            | PYSEC-2023-62 (session cookie cached by proxies – missing `Vary: Cookie`), PYSEC-2026-2151                      |
| **pydantic**      | 1.6.2  | 1                 | 1.10.13              | PYSEC-2026-1812                                                                                                 |
| **python-dotenv** | 0.13.0 | 1                 | 1.2.2                | PYSEC-2026-2270                                                                                                 |
| **requests**      | 2.32.4 | 1                 | 2.33.0               | PYSEC-2026-2275                                                                                                 |
| **idna**          | 3.10   | 1                 | 3.15                 | PYSEC-2026-215                                                                                                  |
| **setuptools**    | 83.0.0 | 1                 | 84.1.0               | GHSA-xmj3-9gf7-h52w                                                                                             |

The critical observation is that **the two most-vulnerable framework packages (Flask, Werkzeug) cannot be fixed by a patch bump.** Every Werkzeug fix after PYSEC-2023-221 lands only in the 3.x line, and Flask 2.1.3 declares `Werkzeug>=2.0` but is not compatible with Werkzeug 3. Clearing these advisories therefore requires a coordinated **Flask 3 + Werkzeug 3** migration, which in turn forces upgrades of Flask-SQLAlchemy, Flask-Migrate, Flask-Babel and flask-marshmallow. Dependabot has repeatedly opened Werkzeug bump PRs (#2912, #2931, #2967) that were closed or left open for this reason.

**Flask-Script (deprecated/abandoned).** Flask-Script 2.0.6 was last released in 2017 and imports `flask._compat`, which was removed in Flask 2.0. We confirmed it is **installed but unimportable**:

```
>>> import flask_script
ModuleNotFoundError: No module named 'flask._compat'
```

CTFd already replaced it in `manage.py` with `flask.cli.FlaskGroup` (upstream issue #2354 / PR #2361), yet `Flask-Script==2.0.6` is **still declared in `pyproject.toml` and `requirements.txt`**. It is dead weight: it adds install time, attack surface and scanner noise, and misleads new contributors.

**Other unmaintained / deprecated dependencies:** `passlib` (unmaintained, broken on 3.13), `freezegun` (used in production code in `CTFd/utils/uploads/uploaders.py` only to fake time for cacheable S3 URLs; upstream issue #2433), and `pydantic 1.x` (end-of-life line).

**Implications.** _Security:_ CTFd is internet-facing and handles authentication, file uploads and S3 signing; known HTTP-layer advisories in Werkzeug/Flask/urllib3 are directly relevant even where exploitability is limited. _Maintainability:_ the project has **no `.github/dependabot.yml`**, so drift is unmanaged, and the longer the Flask 2 → 3 / SQLAlchemy 1.4 → 2 gap grows, the larger and riskier the eventual migration becomes.

### 1.4 Dependency Graph (`pipdeptree`)

`pipdeptree` (with reverse lookups `-r -p flask,werkzeug,sqlalchemy`) shows two tightly coupled clusters that must be upgraded as units:

- **Flask cluster:** `Werkzeug 2.2.3` ← `Flask 2.1.3` ← {`Flask-Babel`, `Flask-Caching`, `flask-marshmallow`, `Flask-Migrate`, `flask-restx`, `Flask-Script`, `Flask-SQLAlchemy`}. Seven extensions hang off a single Flask pin; `flask-restx` additionally constrains Werkzeug directly (`!=2.0.0`).
- **SQLAlchemy cluster:** `SQLAlchemy 1.4.54` ← {`alembic`, `dataset`, `Flask-SQLAlchemy`, `marshmallow-sqlalchemy`, `SQLAlchemy-Utils`}. **`dataset 1.6.2` hard-caps `SQLAlchemy<2.0.0`**, making it the blocking package for any SQLAlchemy 2 migration.
- **Hidden transitive dependencies:** `setuptools` (via `zope.*` → `gevent`) silently supplies `distutils`; `urllib3` reaches CTFd only through `requests` and `botocore` (whose `<1.36` range is in turn pinned by `boto3 1.35.27`); `maxminddb` is pinned `==1.5.4` exactly by `python-geoacumen-city`.

---

## 2. GitHub Issue Analysis

Issues were retrieved live from `https://github.com/CTFd/CTFd` via the GitHub REST search API (queries: _python 3.12/3.13, distutils, flask-script, upgrade flask, sqlalchemy 2, werkzeug, vulnerability, CVE_). The dependency/environment issues fall into four categories:

| Category                                           | Issues              |
| -------------------------------------------------- | ------------------- |
| **A. Python version compatibility**                | #2764, #2810, #3010 |
| **B. Dependency pinning & install failures**       | #2461, #2352        |
| **C. Deprecated / unmaintained libraries**         | #2354, #2433        |
| **D. Security updates & upgrade/migration safety** | #2967, #3061, #3039 |

The ten selected issues (we include both issue reports and the pull requests that track the corresponding work) are the ones our team will target in future phases:

1. **#2764 – "Python 3.13 support?"**

   - **Status:** Closed (Jun–Aug 2025)
   - **Related Modules:** `requirements.txt`, `pyproject.toml`, `.python-version`
   - **Root Cause & Context:** `pip install -r requirements.txt` failed on Python 3.13 because the pinned `gevent 23.9.1` and `Pillow 10.4.0` had no 3.13 wheels and could not build from source. Pins were later raised (gevent 25.5.1, Pillow 13.0.0), but `requires-python` still says `<3.12`, so 3.13 remains officially unsupported – the native-extension build blockers were removed, but the `distutils` / `passlib` blockers were not.

2. **#2810 – "Add python 3.13 for actions"**

   - **Status:** Open PR (since Aug 2025, active discussion)
   - **Related Modules:** `.github/workflows/*.yml`
   - **Root Cause & Context:** All five database CI workflows test only `['3.11']`. Without a newer interpreter in the CI matrix, regressions such as the `distutils` removal are invisible until users hit them; expanding the matrix is a prerequisite for any safe interpreter upgrade.

3. **#3010 – "Migrate to pwdlib from passlib"**

   - **Status:** Open PR (Apr 2026, supersedes closed #2979)
   - **Related Modules:** `CTFd/utils/crypto/__init__.py`, `pyproject.toml` (`passlib`, `bcrypt`)
   - **Root Cause & Context:** `passlib` is unmaintained and breaks on Python ≥ 3.13 (removed `crypt` module); it also forces the old `bcrypt==4.0.1` pin. The PR introduces argon2 hashing while keeping a compatibility layer for legacy `bcrypt_sha256` hashes, which is critical because a careless change would lock every existing user out.

4. **#2461 – "Python package version conflicts"**

   - **Status:** Closed (Jan–Feb 2024)
   - **Related Modules:** `requirements.txt`
   - **Root Cause & Context:** A manually maintained pin `greenlet==2.0.1` conflicted with `gevent 23.9.1`, which requires `greenlet>=3.0rc3` on Python ≥ 3.11, so fresh installs failed. It illustrates how hand-pinned transitive dependencies rot; the project later moved to a `uv.lock`-generated `requirements.txt`, which should be the only way pins are edited.

5. **#2352 – "docker-compose: ModuleNotFoundError: No module named 'flask.\_compat'"**

   - **Status:** Closed (Jul 2023)
   - **Related Modules:** `manage.py`, `docker-entrypoint.sh`, `requirements.txt`
   - **Root Cause & Context:** After Flask was upgraded to 2.x, `manage.py` still imported `flask_script`, which depends on the removed `flask._compat` module, so the Docker container failed on startup. We reproduced the exact same error today by importing the still-installed `flask_script` package, proving the dead pin remains.

6. **#2354 – "Replace manage.py with flask cli"**

   - **Status:** Closed (fixed by PR #2361, Jul 2023)
   - **Related Modules:** `manage.py`, `pyproject.toml`
   - **Root Cause & Context:** Flask-Script is deprecated as of Flask 2.0; `manage.py` was rewritten on top of `flask.cli.FlaskGroup`. However, the cleanup was incomplete – `Flask-Script==2.0.6` was never removed from the dependency list, leaving a residual maintenance item for our team.

7. **#2433 – "Migrate away from freeze gun"**

   - **Status:** Open (since Nov 2023)
   - **Related Modules:** `CTFd/utils/uploads/uploaders.py`, `pyproject.toml`
   - **Root Cause & Context:** `freezegun` is a _testing_ library that appears to be unmaintained, yet it is a runtime dependency because `uploaders.py` freezes the clock to generate cacheable S3 pre-signed URLs. Replacing this with explicit timestamp handling removes an unmaintained runtime dependency and an unusual global-state monkey-patch from production code.

8. **#2967 – "Bump werkzeug from 2.2.3 to 3.1.6"**

   - **Status:** Open Dependabot PR (Feb 2026; predecessors #2646, #2912, #2931 closed unmerged)
   - **Related Modules:** `requirements.txt`, `pyproject.toml`, all Flask-based modules
   - **Root Cause & Context:** Werkzeug 3.x contains the fixes for 9 advisories found by our `pip-audit`, but the bump cannot be merged in isolation because Flask 2.1.3 is incompatible with Werkzeug 3. This is the clearest example of security debt caused by framework lag.

9. **#3061 – "deps: bump urllib3, requests, idna, cryptography to clear known CVEs"**

   - **Status:** Open PR (Jun 2026, active discussion)
   - **Related Modules:** `requirements.txt`, `pyproject.toml`, `uv.lock`
   - **Root Cause & Context:** Four transitive/low-level packages carry published CVEs that scanners report for every CTFd deployment; the PR notes CTFd has no Dependabot configuration so these pins drift. These are low-risk upgrades that stay within the Flask 2 / pydantic 1 constraints, making them the cheapest security win available.

10. **#3039 – "DB migration failed from 3.8.2 to 3.8.3 or 3.8.4"**
    - **Status:** Open (May 2026, active discussion)
    - **Related Modules:** `migrations/versions/`, `CTFd/__init__.py` (`run_upgrade` / version check), `Flask-Migrate`, `alembic`
    - **Root Cause & Context:** On a SQLite instance the upgrade crashes with `no such column: challenges.position` because the new column added in 3.8.3 was queried before the migration ran. This startup path is exactly the `StrictVersion`-based version check in `CTFd/__init__.py`, so any change there (e.g. replacing `distutils`) must be tested against real upgrade paths, and Flask-Migrate 2.5.3 → 4.x upgrades carry the same risk.

---

## 3. Preliminary Maintenance Priorities

Based on the environment audit and issue analysis, our team proposes the following priorities for Phases 3 and 4, ordered by risk reduction per unit of effort:

1. **Replace `distutils` in CTFd's own code with `packaging.version` and a local `strtobool`.**
   _Justification:_ `CTFd/__init__.py` and `CTFd/config.py` currently depend on a `distutils` copy smuggled in by setuptools; removing this is a small, self-contained change that eliminates a guaranteed startup failure on Python ≥ 3.12 (relates to #2764, #3039).

2. **Remove the dead `Flask-Script==2.0.6` dependency.**
   _Justification:_ It is unimportable with the current Flask and unused since `manage.py` moved to `flask.cli` (#2354, #2352); removing it is a zero-risk cleanup that reduces install surface and confusion.

3. **Apply low-risk security bumps (urllib3, requests, idna, cryptography, python-dotenv, pydantic 1.10.x, setuptools).**
   _Justification:_ These clear 17 of the 28 unique `pip-audit` advisories without touching application APIs (#3061), giving the largest immediate security improvement for minimal regression risk.

4. **Plan and execute the Flask 3 + Werkzeug 3 migration (with Flask-SQLAlchemy 3, Flask-Migrate 4, Flask-Babel 4).**
   _Justification:_ The remaining 11 advisories in Flask and Werkzeug can only be fixed on the 3.x lines (#2967), and the seven tightly coupled Flask extensions identified by `pipdeptree` must move together.

5. **Replace unmaintained libraries: `passlib` → `pwdlib`, and remove runtime use of `freezegun`.**
   _Justification:_ `passlib` blocks Python 3.13 and the bcrypt upgrade (#3010), while `freezegun` is an unmaintained test tool used in production upload code (#2433); both changes need backward-compatibility tests for existing password hashes and S3 URLs.

6. **Upgrade the serialization layer (`marshmallow` 2 → 3+, `marshmallow-sqlalchemy`, `flask-marshmallow`) and prepare SQLAlchemy 2.0 by replacing or upgrading `dataset`.**
   _Justification:_ marshmallow 2.x itself uses `distutils.LooseVersion`, so Python 3.12 is impossible without it, and `dataset 1.6.2` hard-caps `SQLAlchemy<2.0`, blocking the ORM upgrade.

7. **Modernise the build/CI environment: multi-version CI matrix (3.11–3.13), Dependabot for `pip`, and a single source of truth for the Python version.**
   _Justification:_ Testing newer interpreters in CI (#2810) and automating dependency PRs prevents the silent drift that produced the current backlog, and makes every priority above verifiable before release.

---

_Appendix – reproduction commands (Windows PowerShell):_

```powershell
python -m venv venv            # created with CPython 3.11.17
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
pip install pip-audit pipdeptree
pip list --outdated
pip-audit -r requirements.txt
pipdeptree
pipdeptree -r -p flask,werkzeug,sqlalchemy
python -W default -c "import CTFd"   # reveals marshmallow/flask-marshmallow distutils warnings
```
