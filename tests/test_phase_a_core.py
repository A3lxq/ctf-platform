"""Phase A verification: data model + auth (incl. self-registration) +
admin CRUD, zero orchestrator integration. Real HTTP against a running
platform instance -- no mocks, same philosophy as ctf-orchestrator's own
test suite. Requires PLATFORM_TEST_URL (default http://127.0.0.1:9200)
to already be running, with PLATFORM_ADMIN_USERNAME/PASSWORD matching
whatever the server was started with -- this suite does not start its
own server, mirroring ctf-orchestrator's tests/test_phase2_boxes.py's
own real (not aspirational) pattern of requiring one already running.

Team names are randomized per process (same reasoning as
ctf-orchestrator's own test files, see their _TEAM_ID_BASE comments) so
concurrent/sequential runs of this file never collide on a unique
constraint.
"""
import os
import secrets as pysecrets
import time

import requests

BASE_URL = os.environ.get("PLATFORM_TEST_URL", "http://127.0.0.1:9200")
ADMIN_USERNAME = os.environ.get("PLATFORM_ADMIN_USERNAME", "admin")
ADMIN_PASSWORD = os.environ.get("PLATFORM_ADMIN_PASSWORD", "testpass123")

_RUN_ID = pysecrets.token_hex(4)


def _team_name(suffix: str) -> str:
    return f"test-{_RUN_ID}-{suffix}"


def _get_form_token() -> str:
    r = requests.get(f"{BASE_URL}/api/auth/register/form-token")
    r.raise_for_status()
    return r.json()["form_token"]


def _register(name: str, password: str, *, website: str = "", wait: bool = True) -> requests.Response:
    token = _get_form_token()
    if wait:
        time.sleep(2.1)  # clear the server's min-fill-time threshold (default 2.0s)
    session = requests.Session()
    resp = session.post(
        f"{BASE_URL}/api/auth/register",
        json={
            "name": name,
            "password": password,
            "confirm_password": password,
            "website": website,
            "form_token": token,
        },
    )
    resp._session = session  # stash for the caller to reuse cookies
    return resp


def _admin_session() -> requests.Session:
    session = requests.Session()
    r = session.post(f"{BASE_URL}/api/auth/admin/login", json={"username": ADMIN_USERNAME, "password": ADMIN_PASSWORD})
    r.raise_for_status()
    return session


def test_registration_rejects_too_fast_submission():
    token = _get_form_token()
    r = requests.post(
        f"{BASE_URL}/api/auth/register",
        json={
            "name": _team_name("toofast"),
            "password": "longenoughpassword",
            "confirm_password": "longenoughpassword",
            "website": "",
            "form_token": token,
        },
    )
    assert r.status_code == 400, r.text


def test_registration_rejects_honeypot_filled():
    r = _register(_team_name("honeypot"), "longenoughpassword", website="http://spam.example")
    assert r.status_code == 400, r.text


def test_registration_rejects_mismatched_passwords():
    token = _get_form_token()
    time.sleep(2.1)
    r = requests.post(
        f"{BASE_URL}/api/auth/register",
        json={
            "name": _team_name("mismatch"),
            "password": "longenoughpassword",
            "confirm_password": "differentpassword",
            "website": "",
            "form_token": token,
        },
    )
    assert r.status_code == 400, r.text


def test_registration_succeeds_and_logs_in():
    name = _team_name("alpha")
    r = _register(name, "alphapassword1")
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["name"] == name
    assert body["disabled"] is False

    # Session cookie set on registration -- confirm /me reflects it.
    me = r._session.get(f"{BASE_URL}/api/auth/me")
    assert me.status_code == 200
    assert me.json() == {"role": "team", "id": body["id"], "name": name}


def test_duplicate_team_name_rejected():
    name = _team_name("dup")
    r1 = _register(name, "firstpassword1")
    assert r1.status_code == 200, r1.text
    r2 = _register(name, "secondpassword1")
    assert r2.status_code == 409, r2.text


def test_wrong_password_rejected():
    name = _team_name("wrongpw")
    r = _register(name, "correctpassword1")
    assert r.status_code == 200, r.text

    bad = requests.post(f"{BASE_URL}/api/auth/team/login", json={"name": name, "password": "incorrectpassword"})
    assert bad.status_code == 401, bad.text

    good = requests.post(f"{BASE_URL}/api/auth/team/login", json={"name": name, "password": "correctpassword1"})
    assert good.status_code == 200, good.text


def test_admin_login_and_team_management():
    name = _team_name("managed")
    reg = _register(name, "managedpassword1")
    assert reg.status_code == 200, reg.text
    team_id = reg.json()["id"]

    admin = _admin_session()

    teams = admin.get(f"{BASE_URL}/api/admin/teams")
    assert teams.status_code == 200
    assert any(t["id"] == team_id for t in teams.json())

    disabled = admin.patch(f"{BASE_URL}/api/admin/teams/{team_id}/disabled", json={"disabled": True})
    assert disabled.status_code == 200
    assert disabled.json()["disabled"] is True

    blocked = requests.post(f"{BASE_URL}/api/auth/team/login", json={"name": name, "password": "managedpassword1"})
    assert blocked.status_code == 403, blocked.text

    re_enabled = admin.patch(f"{BASE_URL}/api/admin/teams/{team_id}/disabled", json={"disabled": False})
    assert re_enabled.status_code == 200

    reset = admin.post(f"{BASE_URL}/api/admin/teams/{team_id}/reset-password", json={"new_password": "newpassword1"})
    assert reset.status_code == 200

    relogin = requests.post(f"{BASE_URL}/api/auth/team/login", json={"name": name, "password": "newpassword1"})
    assert relogin.status_code == 200, relogin.text


def test_game_and_challenge_crud():
    admin = _admin_session()

    game = admin.post(
        f"{BASE_URL}/api/admin/games", json={"name": f"test-game-{_RUN_ID}", "description": "a test game"}
    )
    assert game.status_code == 200, game.text
    game_id = game.json()["id"]
    assert game.json()["status"] == "draft"
    assert game.json()["description"] == "a test game"

    try:
        unknown_box = admin.post(
            f"{BASE_URL}/api/admin/games/{game_id}/challenges",
            json={"box_id": "not-a-real-box", "flag_number": 1, "title": "x", "points": 100},
        )
        assert unknown_box.status_code == 400, unknown_box.text

        chal = admin.post(
            f"{BASE_URL}/api/admin/games/{game_id}/challenges",
            json={"box_id": "noob-orientation-server", "flag_number": 1, "title": "Welcome", "points": 50},
        )
        assert chal.status_code == 200, chal.text

        dup = admin.post(
            f"{BASE_URL}/api/admin/games/{game_id}/challenges",
            json={"box_id": "noob-orientation-server", "flag_number": 1, "title": "Welcome again", "points": 50},
        )
        assert dup.status_code == 400, dup.text

        listed = admin.get(f"{BASE_URL}/api/admin/games/{game_id}/challenges")
        assert listed.status_code == 200
        assert len(listed.json()) == 1
        challenge_id = chal.json()["id"]

        updated = admin.patch(
            f"{BASE_URL}/api/admin/games/{game_id}/challenges/{challenge_id}",
            json={"title": "Welcome, renamed", "points": 75, "description": "new desc"},
        )
        assert updated.status_code == 200, updated.text
        assert updated.json()["title"] == "Welcome, renamed"
        assert updated.json()["points"] == 75

        deleted = admin.delete(f"{BASE_URL}/api/admin/games/{game_id}/challenges/{challenge_id}")
        assert deleted.status_code == 204, deleted.text
        listed_after = admin.get(f"{BASE_URL}/api/admin/games/{game_id}/challenges")
        assert listed_after.json() == []

        started = admin.post(f"{BASE_URL}/api/admin/games/{game_id}/start")
        assert started.status_code == 200, started.text
        assert started.json()["status"] == "running"

        # Multiple games may be RUNNING at once now -- no uniqueness
        # invariant blocks a second game from starting while this one
        # is still running.
        second_game = admin.post(f"{BASE_URL}/api/admin/games", json={"name": f"test-game-2-{_RUN_ID}"})
        assert second_game.status_code == 200
        second_id = second_game.json()["id"]
        second_started = admin.post(f"{BASE_URL}/api/admin/games/{second_id}/start")
        assert second_started.status_code == 200, second_started.text
        assert second_started.json()["status"] == "running"
        admin.post(f"{BASE_URL}/api/admin/games/{second_id}/end")
    finally:
        admin.post(f"{BASE_URL}/api/admin/games/{game_id}/end")


def test_unauthenticated_requests_rejected():
    assert requests.get(f"{BASE_URL}/api/admin/teams").status_code == 401
    assert requests.get(f"{BASE_URL}/api/auth/me").status_code == 401


def test_submission_rate_limit_is_per_team():
    """P1.5: /api/player/submissions throttles a team that scripts it,
    without affecting any other team -- a wrong-flag loop is enough to
    exercise this, no real box/container needed."""
    max_attempts = int(os.environ.get("PLATFORM_SUBMIT_RATE_LIMIT_MAX_ATTEMPTS", "10"))
    admin = _admin_session()
    game = admin.post(f"{BASE_URL}/api/admin/games", json={"name": f"test-ratelimit-game-{_RUN_ID}"})
    assert game.status_code == 200, game.text
    game_id = game.json()["id"]
    try:
        chal = admin.post(
            f"{BASE_URL}/api/admin/games/{game_id}/challenges",
            json={"box_id": "noob-orientation-server", "flag_number": 1, "title": "Welcome", "points": 50},
        )
        assert chal.status_code == 200, chal.text
        challenge_id = chal.json()["id"]
        assert admin.post(f"{BASE_URL}/api/admin/games/{game_id}/start").status_code == 200

        reg_a = _register(_team_name("ratelimit-a"), "ratelimitpassword1")
        assert reg_a.status_code == 200, reg_a.text
        session_a = reg_a._session
        reg_b = _register(_team_name("ratelimit-b"), "ratelimitpassword1")
        assert reg_b.status_code == 200, reg_b.text
        session_b = reg_b._session

        for _ in range(max_attempts):
            r = session_a.post(f"{BASE_URL}/api/player/submissions", json={"challenge_id": challenge_id, "value": "wrong"})
            assert r.status_code == 200, r.text

        blocked = session_a.post(f"{BASE_URL}/api/player/submissions", json={"challenge_id": challenge_id, "value": "wrong"})
        assert blocked.status_code == 429, blocked.text
        assert "detail" in blocked.json()

        unaffected = session_b.post(f"{BASE_URL}/api/player/submissions", json={"challenge_id": challenge_id, "value": "wrong"})
        assert unaffected.status_code == 200, unaffected.text
    finally:
        admin.post(f"{BASE_URL}/api/admin/games/{game_id}/end")


def test_hidden_box_excluded_from_list_and_refused_at_start():
    """P2.3: the admin hidden toggle on BoxDisplay removes a box's
    challenges from the player-facing list and refuses a direct API
    start for it, without touching any other box."""
    admin = _admin_session()
    game = admin.post(f"{BASE_URL}/api/admin/games", json={"name": f"test-hidden-game-{_RUN_ID}"})
    assert game.status_code == 200, game.text
    game_id = game.json()["id"]
    try:
        visible = admin.post(
            f"{BASE_URL}/api/admin/games/{game_id}/challenges",
            json={"box_id": "noob-orientation-server", "flag_number": 1, "title": "Visible", "points": 50},
        )
        assert visible.status_code == 200, visible.text
        hidden_chal = admin.post(
            f"{BASE_URL}/api/admin/games/{game_id}/challenges",
            json={"box_id": "beginner-reading-room", "flag_number": 1, "title": "Hidden", "points": 50},
        )
        assert hidden_chal.status_code == 200, hidden_chal.text
        assert admin.post(f"{BASE_URL}/api/admin/games/{game_id}/start").status_code == 200

        toggled = admin.put(f"{BASE_URL}/api/admin/boxes/beginner-reading-room/display", json={"hidden": True})
        assert toggled.status_code == 200, toggled.text
        assert toggled.json()["hidden"] is True

        reg = _register(_team_name("hiddenbox"), "hiddenboxpassword1")
        assert reg.status_code == 200, reg.text
        session = reg._session

        listing = session.get(f"{BASE_URL}/api/player/games/{game_id}/challenges")
        assert listing.status_code == 200, listing.text
        box_ids = {c["box_id"] for c in listing.json()}
        assert "noob-orientation-server" in box_ids
        assert "beginner-reading-room" not in box_ids

        blocked = session.post(f"{BASE_URL}/api/player/instances", json={"box_id": "beginner-reading-room"})
        assert blocked.status_code == 404, blocked.text
    finally:
        admin.put(f"{BASE_URL}/api/admin/boxes/beginner-reading-room/display", json={"hidden": False})
        admin.post(f"{BASE_URL}/api/admin/games/{game_id}/end")
