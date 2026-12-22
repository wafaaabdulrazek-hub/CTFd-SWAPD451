# CTFd v2.0 Release Notes

CTFd v2.0 is the maintenance release made by the SWAPD451 team (Fall 2026). It fixes bugs, updates old code for newer Python versions, adds tests and adds a full CI/CD pipeline. The full list of changes is in CHANGELOG.md.

## Highlights

- Challenge errors are now shown: when deleting or updating a challenge fails, the admin sees an error message (MAINT-1).
- Removed team members can create or join a new team right away (MAINT-14).
- Admins can set a pattern (regex) for allowed user names (MAINT-20).
- Old Python code was updated: no more `distutils` and no more `datetime.utcnow()` in CTFd's own code (MAINT-2, MAINT-3).
- Better accessibility: pages now declare their language for screen readers (MAINT-4).
- Better documentation: docstrings in CTFd/utils/user, an updated README and Sphinx documentation (MAINT-5).
- Jenkins pipeline: every push is tested, measured and reported to Slack (MAINT-9).

## Quality improvements (v1.0 vs v2.0)

| Metric | v1.0 | v2.0 |
|---|---|---|
| Tests | 723 passed, 1 failed | 730 passed, 0 failed |
| Line coverage (pytest) | 85% | 85% (minimum of 80% checked by Jenkins) |
| Code smells (SonarQube) | 74 | 56 |
| Technical debt (SonarQube) | 6h 25min | 4h 55min |
| Reliability issues (SonarQube) | 480 | 458 |
| Duplications (SonarQube) | 19.8% | 19.8% |

## Known issues

- The export and import feature (CTFd/utils/exports) has low test coverage, and its import_ctf function is very complex (Radon grade F).
- Some of the most complex functions are unchanged, for example ChallengeAttempt.post and register (Radon grade F).
- The JavaScript front-end has no automated tests, so SonarQube coverage (Python and JavaScript together) is about 52%.
- Deprecation warnings still appear during the tests. Most come from libraries (marshmallow, flask_marshmallow, flask_caching, flask_restx) and need library upgrades. One comes from CTFd's own code (CTFd/utils/config/pages.py, SQLAlchemy 2.0 warning).
- The release package is a ZIP archive. A Docker image is not built by the pipeline, because the Jenkins container has no Docker.
