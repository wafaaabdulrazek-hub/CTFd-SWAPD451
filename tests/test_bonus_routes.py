"""Bonus: visit key CTFd routes with Flask's test client."""
from tests.helpers import (
    create_ctfd,
    destroy_ctfd,
    gen_challenge,
    login_as_user,
    register_user,
)


def test_public_pages_load():
    """Anyone can open the main public pages without logging in."""
    app = create_ctfd()
    with app.app_context():
        client = app.test_client()
        for url in ["/", "/login", "/register", "/scoreboard"]:
            assert client.get(url).status_code == 200, url
    destroy_ctfd(app)


def test_user_login_and_challenges():
    """A registered user can log in and see the challenges page and API."""
    app = create_ctfd()
    with app.app_context():
        register_user(app)
        gen_challenge(app.db)
        client = login_as_user(app)
        assert client.get("/challenges").status_code == 200
        response = client.get("/api/v1/challenges")
        assert response.status_code == 200
        assert len(response.get_json()["data"]) == 1
    destroy_ctfd(app)


def test_normal_user_cannot_open_admin():
    """A normal user is sent away from the admin panel."""
    app = create_ctfd()
    with app.app_context():
        register_user(app)
        client = login_as_user(app)
        assert client.get("/admin/challenges").status_code in (302, 403)
    destroy_ctfd(app)


def test_admin_can_open_admin():
    """The admin account can open the admin panel."""
    app = create_ctfd()
    with app.app_context():
        client = login_as_user(app, name="admin")
        assert client.get("/admin/challenges").status_code == 200
    destroy_ctfd(app)
