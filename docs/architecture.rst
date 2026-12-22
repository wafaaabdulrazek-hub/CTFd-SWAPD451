Architecture
============

CTFd is a Flask web application. Its main parts are:

* **Application factory** (``CTFd/__init__.py``): creates the Flask app, loads the configuration and registers all parts.
* **Web pages** (``CTFd/views.py``, ``CTFd/auth.py``, ``CTFd/challenges.py``, ``CTFd/scoreboard.py``): Flask blueprints that return HTML pages.
* **Admin panel** (``CTFd/admin/``): pages for managing challenges, users, teams and settings.
* **REST API** (``CTFd/api/v1/``): JSON endpoints built with Flask-RESTX, used by the front-end.
* **Database models** (``CTFd/models/__init__.py``): SQLAlchemy classes such as Users, Teams, Challenges and Submissions.
* **Schemas** (``CTFd/schemas/``): Marshmallow classes that check and convert data for the API.
* **Plugins** (``CTFd/plugins/``): challenge types and flag types that can be extended.
* **Themes** (``CTFd/themes/``): Jinja templates and JavaScript for the user interface.
* **Utilities** (``CTFd/utils/``): shared helpers for users, configuration, exports, updates and more.
