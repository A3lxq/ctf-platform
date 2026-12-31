"""Team self-registration (open to anyone -- this is a public event, not
invite-only, per explicit decision) + team/admin login. Anti-abuse on
registration is deliberately zero-cost: no paid CAPTCHA/reCAPTCHA
service, no budget for one. Three independent, free checks instead:
a honeypot field, a signed minimum-fill-time token, and an in-memory
per-IP sliding-window rate limit."""
import secrets
import time

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import config, models, schemas, security

router = APIRouter(prefix="/api/auth", tags=["auth"])

# In-memory sliding windows. Single process, no --workers (same
# constraint the orchestrator's own reaper imposes on itself) -- no new
# infra needed at this scale.
_register_attempts: dict[str, list[float]] = {}
_login_attempts: dict[str, list[float]] = {}


def _check_register_rate_limit(client_ip: str) -> None:
    now = time.monotonic()
    window_start = now - config.REGISTER_RATE_LIMIT_WINDOW_SECONDS
    attempts = [t for t in _register_attempts.get(client_ip, []) if t >= window_start]
    if len(attempts) >= config.REGISTER_RATE_LIMIT_MAX_ATTEMPTS:
        raise HTTPException(status_code=429, detail="too many registration attempts, try again later")
    attempts.append(now)
    _register_attempts[client_ip] = attempts


def _check_login_rate_limit(key: str) -> None:
    """Only inspects the existing failure count against the window --
    does NOT append anything itself. Appending here too (as an earlier
    version of this function did) double-counted every failed attempt
    (once from this check, once from _record_login_failure below),
    which quietly cut the real "10 failures" budget to ~5 and could
    429 a legitimate login attempt that would otherwise have succeeded,
    before its password was ever even checked. Only actual failures
    (recorded below) consume budget; a successful login never does."""
    now = time.monotonic()
    window_start = now - config.LOGIN_RATE_LIMIT_WINDOW_SECONDS
    attempts = [t for t in _login_attempts.get(key, []) if t >= window_start]
    _login_attempts[key] = attempts
    if len(attempts) >= config.LOGIN_RATE_LIMIT_MAX_ATTEMPTS:
        raise HTTPException(status_code=429, detail="too many login attempts, try again later")


def _record_login_failure(key: str) -> None:
    now = time.monotonic()
    attempts = _login_attempts.setdefault(key, [])
    attempts.append(now)
    _login_attempts[key] = attempts


def _clear_login_attempts(key: str) -> None:
    _login_attempts.pop(key, None)


@router.get("/register/form-token")
def get_register_form_token() -> dict:
    """The register page (web/routes.py) calls this -- or embeds the
    token server-side directly when rendering the template -- to get a
    signed, timestamped token for the minimum-fill-time check below."""
    return {"form_token": security.make_form_token()}


@router.post("/register", response_model=schemas.TeamResponse)
def register_team(req: schemas.TeamRegisterRequest, request: Request, db: Session = Depends(security.get_db)):
    if req.password != req.confirm_password:
        raise HTTPException(status_code=400, detail="passwords do not match")

    # Honeypot: real users never see or fill this field (hidden via
    # CSS in the template). Any value present means a generic bot
    # form-filler touched it.
    if req.website.strip():
        raise HTTPException(status_code=400, detail="registration rejected")

    # Minimum-fill-time: reject a submission that arrives faster than a
    # human plausibly could have read the form and typed a password.
    try:
        age = security.form_token_age_seconds(req.form_token)
    except ValueError:
        raise HTTPException(status_code=400, detail="registration form expired, please reload and try again")
    if age < config.REGISTER_MIN_FILL_SECONDS:
        raise HTTPException(status_code=400, detail="registration rejected")

    client_ip = request.client.host if request.client else "unknown"
    _check_register_rate_limit(client_ip)

    existing = db.execute(select(models.Team).where(models.Team.name == req.name)).scalar_one_or_none()
    if existing is not None:
        raise HTTPException(status_code=409, detail="team name already taken")

    password_hash, password_salt = security.hash_password(req.password)
    team = models.Team(
        name=req.name,
        password_hash=password_hash,
        password_salt=password_salt,
        team_secret=secrets.token_hex(32),
    )
    db.add(team)
    db.commit()
    db.refresh(team)

    request.session.clear()
    request.session["team_id"] = team.id
    request.session["team_sv"] = team.session_version
    return team


@router.post("/team/login", response_model=schemas.TeamResponse)
def login_team(req: schemas.TeamLoginRequest, request: Request, db: Session = Depends(security.get_db)):
    client_ip = request.client.host if request.client else "unknown"
    _check_login_rate_limit(f"team:{client_ip}:{req.name}")
    team = db.execute(select(models.Team).where(models.Team.name == req.name)).scalar_one_or_none()
    if team is None or not security.verify_password(req.password, team.password_hash, team.password_salt):
        _record_login_failure(f"team:{client_ip}:{req.name}")
        raise HTTPException(status_code=401, detail="invalid name or password")
    _clear_login_attempts(f"team:{client_ip}:{req.name}")
    if team.disabled:
        raise HTTPException(status_code=403, detail="this team has been disabled")
    # Clear first: this only ever set team_id, never touching/popping a
    # pre-existing admin_id from the same session -- logging in as a
    # team on a session that was already an admin session (or vice versa
    # below) left one cookie valid as BOTH roles simultaneously (confirmed
    # live), since current_team/current_admin each only check their own
    # key. logout() already clears everything; login should too.
    request.session.clear()
    request.session["team_id"] = team.id
    request.session["team_sv"] = team.session_version
    return team


@router.post("/admin/login")
def login_admin(req: schemas.AdminLoginRequest, request: Request, db: Session = Depends(security.get_db)):
    client_ip = request.client.host if request.client else "unknown"
    _check_login_rate_limit(f"admin:{client_ip}:{req.username}")
    admin = db.execute(select(models.Admin).where(models.Admin.username == req.username)).scalar_one_or_none()
    if admin is None or not security.verify_password(req.password, admin.password_hash, admin.password_salt):
        _record_login_failure(f"admin:{client_ip}:{req.username}")
        raise HTTPException(status_code=401, detail="invalid username or password")
    _clear_login_attempts(f"admin:{client_ip}:{req.username}")
    # See login_team's comment -- same role-mixing fix.
    request.session.clear()
    request.session["admin_id"] = admin.id
    request.session["admin_sv"] = admin.session_version
    return {"username": admin.username}


@router.post("/logout")
def logout(request: Request, db: Session = Depends(security.get_db)) -> dict:
    # Bump whichever identity this session belongs to before clearing the
    # cookie -- clearing alone only forgets the cookie THIS browser holds;
    # it does nothing to any other copy of the same signed cookie (a
    # second device, or one captured in transit), which stayed valid for
    # its full max_age regardless of logout (confirmed live). Incrementing
    # session_version invalidates every other outstanding session for this
    # identity too -- the same "log out everywhere" a version bump always
    # implies, and no worse than what disabling+re-enabling a team already
    # does by accident today.
    team_id = request.session.get("team_id")
    admin_id = request.session.get("admin_id")
    if team_id is not None:
        team = db.get(models.Team, team_id)
        if team is not None:
            team.session_version += 1
            db.commit()
    elif admin_id is not None:
        admin = db.get(models.Admin, admin_id)
        if admin is not None:
            admin.session_version += 1
            db.commit()
    request.session.clear()
    return {"ok": True}


@router.get("/me")
def me(request: Request, db: Session = Depends(security.get_db)) -> dict:
    team_id = request.session.get("team_id")
    admin_id = request.session.get("admin_id")
    if team_id is not None:
        team = db.get(models.Team, team_id)
        # Same disabled + session_version checks security.current_team
        # applies everywhere else -- without them, a disabled team, or a
        # cookie from before a logout/password reset, kept looking
        # logged-in here (confirmed live for disabled) even though every
        # real endpoint already correctly 401s it, leaving a frontend
        # that trusts /me to gate its UI shell with no way to show
        # "your team was disabled" or "your session expired."
        if (
            team is not None
            and not team.disabled
            and request.session.get("team_sv") == team.session_version
        ):
            return {"role": "team", "id": team.id, "name": team.name}
    if admin_id is not None:
        admin = db.get(models.Admin, admin_id)
        if admin is not None and request.session.get("admin_sv") == admin.session_version:
            return {"role": "admin", "id": admin.id, "username": admin.username}
    raise HTTPException(status_code=401, detail="not logged in")
