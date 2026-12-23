from memory_profiler import profile
from tests.helpers import create_ctfd, destroy_ctfd, register_user, login_as_user


@profile
def run():
    app = create_ctfd()
    register_user(app)
    client = login_as_user(app)
    for _ in range(50):
        client.get("/challenges")
        client.get("/api/v1/challenges")
        client.get("/scoreboard")
    destroy_ctfd(app)


if __name__ == "__main__":
    run()
