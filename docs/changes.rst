Changes in v2.0
===============

The full list is in ``CHANGELOG.md``. Every change is linked to a Jira issue.

* **MAINT-1:** Show an error message when deleting or updating a challenge fails.
* **MAINT-2:** Replace the deprecated ``datetime.utcnow()`` with timezone-aware ``datetime.now()``.
* **MAINT-3:** Replace the removed ``distutils`` module with ``packaging.version`` and a local ``strtobool``.
* **MAINT-4:** Add the ``lang`` attribute to the ``<html>`` tag in the base templates.
* **MAINT-5:** Add docstrings to all functions in ``CTFd/utils/user`` (see :doc:`api`).
* **MAINT-9:** Jenkins CI/CD pipeline with tests, coverage, SonarQube, packaging and Slack notifications.
* **MAINT-10:** Fix the failing update check test.
* **MAINT-14:** Clear the user cache when an admin removes a team member.
* **MAINT-20:** Validate user names against an optional pattern set by the admin.
