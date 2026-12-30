import os
import warnings
from pathlib import Path

DATABASE_URL = os.environ.get("PLATFORM_DATABASE_URL", "sqlite:///./platform.db")

# Where the orchestrator (ctf-orchestrator) is reachable. Never exposed
# publicly itself -- only this platform's own backend talks to it, same
# relationship GZCTF's BoxOrchestratorClient had.
ORCHESTRATOR_URL = os.environ.get("PLATFORM_ORCHESTRATOR_URL", "http://127.0.0.1:9100")
ORCHESTRATOR_AUTH_TOKEN = os.environ.get("PLATFORM_ORCHESTRATOR_AUTH_TOKEN")  # None = no auth header sent

# "development" or "production" -- gates every HTTPS-only behavior below
# (HSTS, the Secure cookie flag, and disabling the auto-generated API
# docs). Defaults to "production" so the safe behavior is what you get
# if you forget to set this, not the other way around -- local dev must
# explicitly opt out by setting APP_ENV=development.
_APP_ENV_ALIASES = {
    "": "production",
    "production": "production",
    "prod": "production",
    "development": "development",
    "dev": "development",
}
_raw_app_env = os.environ.get("APP_ENV", "production").strip().lower()
try:
    APP_ENV = _APP_ENV_ALIASES[_raw_app_env]
except KeyError:
    raise ValueError(
        f"Invalid APP_ENV {_raw_app_env!r}: expected 'production'/'prod' or 'development'/'dev'"
    ) from None

SESSION_SECRET = os.environ.get("PLATFORM_SESSION_SECRET", "")
if not SESSION_SECRET:
    if APP_ENV != "development":
        raise RuntimeError(
            "PLATFORM_SESSION_SECRET is not set -- required outside development; "
            "set a strong random secret (e.g. `openssl rand -hex 32`)"
        )
    warnings.warn(
        "PLATFORM_SESSION_SECRET is not set; using insecure development fallback -- "
        "set a strong random secret outside local development",
        UserWarning,
        stacklevel=2,
    )
    SESSION_SECRET = "dev-only-insecure-secret-change-me"
SESSION_COOKIE_NAME = "ctf_platform_session"

# First admin account, bootstrapped at startup if the Admin table is
# empty -- no public admin-registration endpoint exists anywhere.
ADMIN_BOOTSTRAP_USERNAME = os.environ.get("PLATFORM_ADMIN_USERNAME")
ADMIN_BOOTSTRAP_PASSWORD = os.environ.get("PLATFORM_ADMIN_PASSWORD")

# Anti-abuse on team self-registration (see api/auth.py) -- zero-cost,
# no paid CAPTCHA service, no budget for one.
REGISTER_MIN_FILL_SECONDS = float(os.environ.get("PLATFORM_REGISTER_MIN_FILL_SECONDS", "2.0"))
REGISTER_RATE_LIMIT_MAX_ATTEMPTS = int(os.environ.get("PLATFORM_REGISTER_RATE_LIMIT_MAX_ATTEMPTS", "5"))
REGISTER_RATE_LIMIT_WINDOW_SECONDS = int(os.environ.get("PLATFORM_REGISTER_RATE_LIMIT_WINDOW_SECONDS", "600"))

# Login brute-force throttle (team + admin login, see api/auth.py) --
# a dedicated budget, deliberately separate from the registration
# limits above: 10 *failed* attempts per (scope, IP, username) in a
# 10-minute window before a 429. Kept distinct from
# REGISTER_RATE_LIMIT_MAX_ATTEMPTS (5) so a legitimate admin/team that
# mistypes a password a few times never gets anywhere near the limit.
LOGIN_RATE_LIMIT_MAX_ATTEMPTS = int(os.environ.get("PLATFORM_LOGIN_RATE_LIMIT_MAX_ATTEMPTS", "10"))
LOGIN_RATE_LIMIT_WINDOW_SECONDS = int(os.environ.get("PLATFORM_LOGIN_RATE_LIMIT_WINDOW_SECONDS", "600"))

# Flag submission throttle (see api/player.py) -- only registration and
# login had a limiter before this; a team scripting /api/player/submissions
# could otherwise hammer it as fast as the HTTP stack allows.
SUBMIT_RATE_LIMIT_MAX_ATTEMPTS = int(os.environ.get("PLATFORM_SUBMIT_RATE_LIMIT_MAX_ATTEMPTS", "10"))
SUBMIT_RATE_LIMIT_WINDOW_SECONDS = int(os.environ.get("PLATFORM_SUBMIT_RATE_LIMIT_WINDOW_SECONDS", "60"))

PBKDF2_ITERATIONS = int(os.environ.get("PLATFORM_PBKDF2_ITERATIONS", "310000"))

# How often the background sweep (reconciliation.py) re-syncs every
# non-DESTROYED TeamInstance against the orchestrator's own authoritative
# state -- catches an instance the orchestrator's own reaper destroyed
# for expiring, independently of this platform ever being told. Same
# role as the orchestrator's own REAPER_INTERVAL_SECONDS.
RECONCILIATION_INTERVAL_SECONDS = int(os.environ.get("PLATFORM_RECONCILIATION_INTERVAL_SECONDS", "60"))

# The admin instance dashboard (api/admin.py's list_instances) refreshes
# a row from the orchestrator only if it's older than this -- avoids an
# orchestrator round-trip per instance on every dashboard page load.
INSTANCE_STALENESS_SECONDS = int(os.environ.get("PLATFORM_INSTANCE_STALENESS_SECONDS", "30"))

# Where uploaded banner/icon images (event + per-box) are saved --
# anchored to this file (not the CWD) so it lands under main.py's
# /static mount wherever the app is launched from; env override unchanged.
UPLOADS_DIR = os.environ.get("PLATFORM_UPLOADS_DIR", Path(__file__).resolve().parent / "static" / "uploads")
UPLOADS_URL_PREFIX = "/static/uploads"
