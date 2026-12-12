from CTFd.models import Teams, Users
from CTFd.utils.user import get_user_attrs
from tests.helpers import (
    create_ctfd,
    destroy_ctfd,
    gen_team,
    login_as_user,
)


def test_removed_user_can_create_team_right_away():
    """MAINT-14 (#3128): after an admin removes a user from a team,
    the user can create a new team at once (no 5 minute cache wait)"""
    app = create_ctfd(user_mode="teams")
    with app.app_context():
        team = gen_team(app.db, member_count=2)
        user = team.members[0]
        user_id = user.id
        name = user.name

        # Fill the cache with the old data (user is in the team)
        assert get_user_attrs(user_id=user_id).team_id == team.id

        with login_as_user(app, name="admin") as admin:
            r = admin.delete(
                f"/api/v1/teams/{team.id}/members", json={"user_id": user_id}
            )
            assert r.status_code == 200

        # The cache must now show that the user has no team
        assert get_user_attrs(user_id=user_id).team_id is None

        with login_as_user(app, name=name) as client:
            r = client.get("/teams/new")
            with client.session_transaction() as sess:
                data = {
                    "name": "brand new team",
                    "password": "password",
                    "nonce": sess.get("nonce"),
                }
            r = client.post("/teams/new", data=data)
            assert r.status_code == 302

        new_team = Teams.query.filter_by(name="brand new team").first()
        assert new_team is not None
        assert Users.query.filter_by(id=user_id).first().team_id == new_team.id
    destroy_ctfd(app)
