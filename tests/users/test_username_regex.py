from CTFd.models import Users
from CTFd.utils import set_config
from tests.helpers import create_ctfd, destroy_ctfd, login_as_user, register_user


def test_register_rejects_name_not_matching_username_regex():
    """MAINT-20 (#2680): names must match the admin setting username_regex"""
    app = create_ctfd()
    with app.app_context():
        set_config("username_regex", r"^[^\s]{1,24}$")
        register_user(app, name="has space", raise_for_error=False)
        assert Users.query.filter_by(name="has space").count() == 0
        register_user(app, name="a" * 25, raise_for_error=False)
        assert Users.query.filter_by(name="a" * 25).count() == 0
        register_user(app, name="nospace")
        assert Users.query.filter_by(name="nospace").count() == 1
    destroy_ctfd(app)


def test_register_allows_any_name_without_username_regex():
    """Without the setting, names work exactly as before"""
    app = create_ctfd()
    with app.app_context():
        register_user(app, name="has space")
        assert Users.query.filter_by(name="has space").count() == 1
    destroy_ctfd(app)


def test_name_change_must_match_username_regex():
    """A user cannot change their name to one that breaks username_regex"""
    app = create_ctfd()
    with app.app_context():
        register_user(app, name="user1")
        set_config("username_regex", r"^[^\s]{1,24}$")
        with login_as_user(app, name="user1") as client:
            r = client.patch("/api/v1/users/me", json={"name": "bad name"})
            assert r.status_code == 400
            r = client.patch("/api/v1/users/me", json={"name": "goodname"})
            assert r.status_code == 200
    destroy_ctfd(app)


def test_broken_username_regex_does_not_block_registration():
    """A broken regex in the settings is ignored instead of blocking everyone"""
    app = create_ctfd()
    with app.app_context():
        set_config("username_regex", "[unclosed")
        register_user(app, name="user2")
        assert Users.query.filter_by(name="user2").count() == 1
    destroy_ctfd(app)
