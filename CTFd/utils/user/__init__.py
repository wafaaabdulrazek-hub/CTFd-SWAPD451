import datetime  # noqa: I001
import re

from flask import abort
from flask import current_app as app
from flask import redirect, request, session, url_for

from CTFd.cache import cache, clear_user_session
from CTFd.constants.languages import Languages
from CTFd.constants.teams import TeamAttrs
from CTFd.constants.users import UserAttrs
from CTFd.models import Fails, Teams, Tracking, Users, db
from CTFd.utils import get_config
from CTFd.utils.security.auth import logout_user
from CTFd.utils.security.signing import hmac


def get_current_user():
    """Return the logged-in user, or None if nobody is logged in.

    If the session hash no longer matches the user's password (for example after
    a password change), the user is logged out and the request is aborted."""
    if authed():
        user = Users.query.filter_by(id=session["id"]).first()

        # Check if the session is still valid
        session_hash = session.get("hash")
        if session_hash:
            if session_hash != hmac(user.password):
                logout_user()
                if request.is_json:
                    error = 401
                else:
                    error = redirect(url_for("auth.login", next=request.full_path))
                abort(error)

        return user
    else:
        return None


def get_current_user_attrs():
    """Return the cached attributes (UserAttrs) of the logged-in user, or None."""
    if authed():
        try:
            return get_user_attrs(user_id=session["id"])
        except TypeError:
            clear_user_session(user_id=session["id"])
            return get_user_attrs(user_id=session["id"])
    else:
        return None


@cache.memoize(timeout=300)
def get_user_attrs(user_id):
    """Return the attributes (UserAttrs) of the user with ``user_id``, or None.

    The result is cached for 5 minutes."""
    user = Users.query.filter_by(id=user_id).first()
    if user:
        d = {}
        for field in UserAttrs._fields:
            d[field] = getattr(user, field)
        return UserAttrs(**d)
    return None


@cache.memoize(timeout=300)
def get_user_place(user_id):
    """Return the scoreboard place of the user's account, or None. Cached for 5 minutes."""
    user = Users.query.filter_by(id=user_id).first()
    if user and user.account:
        return user.account.place
    return None


@cache.memoize(timeout=300)
def get_user_score(user_id):
    """Return the score of the user's account, or None. Cached for 5 minutes."""
    user = Users.query.filter_by(id=user_id).first()
    if user and user.account:
        return user.account.score
    return None


@cache.memoize(timeout=300)
def get_team_place(team_id):
    """Return the scoreboard place of the team with ``team_id``, or None. Cached for 5 minutes."""
    team = Teams.query.filter_by(id=team_id).first()
    if team:
        return team.place
    return None


@cache.memoize(timeout=300)
def get_team_score(team_id):
    """Return the score of the team with ``team_id``, or None. Cached for 5 minutes."""
    team = Teams.query.filter_by(id=team_id).first()
    if team:
        return team.score
    return None


@cache.memoize(timeout=300)
def get_user_schema(user_id, user_type):
    """Serialize the user with ``user_id`` using UserSchema for the given view ``user_type``.

    The result is cached for 5 minutes."""
    from CTFd.schemas.users import UserSchema

    user = Users.query.filter_by(id=user_id).first()
    response = UserSchema(view=user_type).dump(user)
    return response


def get_user_public_api(user_id, user_type):
    """Build the public API response for a user.

    Adds the place and score only when scores are visible.
    Returns a tuple ``(success, data, status_code)``."""
    from CTFd.utils.config.visibility import scores_visible

    # We cache the schema generation as it's easier to invalidate than this function response
    response = get_user_schema(user_id=user_id, user_type=user_type)
    if response.errors:
        success = False
        data = response.errors
        status_code = 400
        return success, data, status_code

    if scores_visible():
        response.data["place"] = get_user_place(user_id=user_id)
        response.data["score"] = get_user_score(user_id=user_id)
    else:
        response.data["place"] = None
        response.data["score"] = None

    success = True
    data = response.data
    status_code = 200
    return success, data, status_code


@cache.memoize(timeout=300)
def get_team_schema(team_id, user_type):
    """Serialize the team with ``team_id`` using TeamSchema for the given view ``user_type``.

    The result is cached for 5 minutes."""
    from CTFd.schemas.teams import TeamSchema

    team = Teams.query.filter_by(id=team_id).first()
    schema = TeamSchema(view=user_type)
    response = schema.dump(team)
    return response


def get_team_public_api(team_id, user_type):
    """Build the public API response for a team.

    Adds the place and score only when scores are visible.
    Returns a tuple ``(success, data, status_code)``."""
    from CTFd.utils.config.visibility import scores_visible

    # We cache the schema generation as it's easier to invalidate than this function response
    response = get_team_schema(team_id=team_id, user_type=user_type)
    if response.errors:
        success = False
        data = response.errors
        status_code = 400
        return success, data, status_code

    if scores_visible():
        response.data["place"] = get_team_place(team_id=team_id)
        response.data["score"] = get_team_score(team_id=team_id)
    else:
        response.data["place"] = None
        response.data["score"] = None

    success = True
    data = response.data
    status_code = 200
    return success, data, status_code


def get_current_team():
    """Return the team of the logged-in user, or None if nobody is logged in."""
    if authed():
        user = get_current_user()
        return user.team
    else:
        return None


def get_current_team_attrs():
    """Return the cached attributes (TeamAttrs) of the logged-in user's team, or None."""
    if authed():
        try:
            user = get_user_attrs(user_id=session["id"])
        except TypeError:
            clear_user_session(user_id=session["id"])
            user = get_user_attrs(user_id=session["id"])
        if user and user.team_id:
            return get_team_attrs(team_id=user.team_id)
    return None


@cache.memoize(timeout=300)
def get_team_attrs(team_id):
    """Return the attributes (TeamAttrs) of the team with ``team_id``, or None.

    The result is cached for 5 minutes."""
    team = Teams.query.filter_by(id=team_id).first()
    if team:
        d = {}
        for field in TeamAttrs._fields:
            d[field] = getattr(team, field)
        return TeamAttrs(**d)
    return None


def get_current_user_type(fallback=None):
    """Return the type of the logged-in user (for example "user" or "admin").

    Returns ``fallback`` if nobody is logged in."""
    if authed():
        user = get_current_user_attrs()
        if user and user.type:
            return user.type
    else:
        return fallback


def authed():
    """Return True if a user is logged in (the session has a user id)."""
    return bool(session.get("id", False))


def is_admin():
    """Return True if the logged-in user is an admin."""
    if authed():
        user = get_current_user_attrs()
        if user and user.type:
            return user.type == "admin"
    else:
        return False


def is_verified():
    """Return True if the current user's email is verified.

    If email verification is turned off in the config, everyone counts as verified."""
    if get_config("verify_emails"):
        user = get_current_user_attrs()
        if user:
            return user.verified
        else:
            return False
    # If config doesn't specify to verify emails, then everyone is 'verified'
    else:
        return True


def get_ip(req=None):
    """Returns the IP address of the currently in scope request. The approach is to define a list of trusted proxies
    (in this case the local network), and only trust the most recently defined untrusted IP address.
    Taken from http://stackoverflow.com/a/22936947/4285524 but the generator there makes no sense.
    The trusted_proxies regexes is taken from Ruby on Rails.

    This has issues if the clients are also on the local network so you can remove proxies from config.py.

    CTFd does not use IP address for anything besides cursory tracking of teams and it is ill-advised to do much
    more than that if you do not know what you're doing.
    """
    if req is None:
        req = request
    trusted_proxies = app.config["TRUSTED_PROXIES"]
    combined = "(" + ")|(".join(trusted_proxies) + ")"
    route = req.access_route + [req.remote_addr]
    for addr in reversed(route):
        if not re.match(combined, addr):  # IP is not trusted but we trust the proxies
            remote_addr = addr
            break
    else:
        remote_addr = req.remote_addr
    return remote_addr


def get_locale():
    # Use the user's preferred language
    """Return the language to show the page in.

    Order: the user's chosen language, then the language cookie, then the
    admin's default language, then the best match from the browser."""
    if authed():
        user = get_current_user_attrs()
        if user and user.language:
            return user.language
    # Use cookie language
    cookie_lang = request.cookies.get("language")
    if cookie_lang and cookie_lang in Languages.values():
        return cookie_lang
    # Use the admin's default language
    default_locale = get_config("default_locale")
    if default_locale:
        return default_locale
    # Detect the user's browser specified language
    languages = Languages.values()
    return request.accept_languages.best_match(languages)


def get_current_user_recent_ips():
    """Return the IP addresses the logged-in user used in the last hour, or None."""
    if authed():
        return get_user_recent_ips(user_id=session["id"])
    else:
        return None


@cache.memoize(timeout=300)
def get_user_recent_ips(user_id):
    """Return the set of IP addresses the user with ``user_id`` used in the last hour.

    The result is cached for 5 minutes."""
    hour_ago = datetime.datetime.now(datetime.timezone.utc).replace(
        tzinfo=None
    ) - datetime.timedelta(hours=1)
    addrs = (
        Tracking.query.with_entities(Tracking.ip.distinct())
        .filter(Tracking.user_id == user_id, Tracking.date >= hour_ago)
        .all()
    )
    return {ip for (ip,) in addrs}


def get_wrong_submissions_per_minute(account_id, return_objects=False):
    """
    Get incorrect submissions per minute.

    TODO: CTFd 4.0 Consider removal

    :param account_id:
    :return:
    """
    one_min_ago = datetime.datetime.now(datetime.timezone.utc).replace(
        tzinfo=None
    ) + datetime.timedelta(minutes=-1)
    fails = db.session.query(Fails).filter(
        Fails.account_id == account_id, Fails.date >= one_min_ago
    )
    if return_objects:
        return fails.order_by(Fails.id.asc()).all()
    else:
        return len(fails.all())


def get_wrong_submissions_per_delta(account_id, challenge_id=None, delta=None):
    """Return the wrong submissions (Fails) of an account in a recent time window.

    ``delta`` is a negative timedelta (default: the last minute). If
    ``challenge_id`` is given, only fails for that challenge are returned.
    Results are ordered from oldest to newest."""
    if delta is None:
        delta = datetime.timedelta(minutes=-1)
    delta_ago = (
        datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None) + delta
    )
    fails = db.session.query(Fails).filter(
        Fails.account_id == account_id, Fails.date >= delta_ago
    )
    if challenge_id:
        fails = fails.filter(Fails.challenge_id == challenge_id)
    return fails.order_by(Fails.id.asc()).all()
