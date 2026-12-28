import asyncio
import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.middleware.sessions import SessionMiddleware

from . import config, reconciliation, security
from .api import admin, auth, player, public
from .models import Admin, get_session, init_db
from .web import routes as web_routes

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def bootstrap_admin() -> None:
    """The only way an Admin row ever gets created -- no public
    admin-registration endpoint exists anywhere. Runs once at startup;
    no-ops once any Admin row exists."""
    if not config.ADMIN_BOOTSTRAP_USERNAME or not config.ADMIN_BOOTSTRAP_PASSWORD:
        logger.warning("PLATFORM_ADMIN_USERNAME/PLATFORM_ADMIN_PASSWORD not set -- no admin account bootstrapped")
        return
    db = get_session()
    try:
        if db.query(Admin).count() > 0:
            return
        password_hash, password_salt = security.hash_password(config.ADMIN_BOOTSTRAP_PASSWORD)
        db.add(Admin(username=config.ADMIN_BOOTSTRAP_USERNAME, password_hash=password_hash, password_salt=password_salt))
        db.commit()
        logger.info("bootstrapped admin account %r", config.ADMIN_BOOTSTRAP_USERNAME)
    finally:
        db.close()


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    bootstrap_admin()
    reconciliation_task = asyncio.create_task(reconciliation.run_forever())
    yield
    reconciliation_task.cancel()


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Response headers that cost nothing to send and close off the
    Burp-flagged clickjacking/MIME-sniffing/referrer-leak findings --
    applied to every response (including errors and /static) since
    this wraps the whole app, not a per-route dependency."""

    async def dispatch(self, request, call_next):
        response = await call_next(request)
        response.headers["Content-Security-Policy"] = "frame-ancestors 'none'"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
        if config.APP_ENV == "production":
            response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        return response


# In production the auto-generated API docs hand out a full endpoint/
# schema map (including admin routes) for free; disabled there, left on
# in development where that's a convenience, not a leak.
_docs_kwargs = {"docs_url": None, "redoc_url": None, "openapi_url": None} if config.APP_ENV == "production" else {}
app = FastAPI(title="ctf-platform", lifespan=lifespan, **_docs_kwargs)
app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(
    SessionMiddleware,
    secret_key=config.SESSION_SECRET,
    session_cookie=config.SESSION_COOKIE_NAME,
    https_only=(config.APP_ENV == "production"),
    same_site="lax",
)
app.include_router(auth.router)
app.include_router(admin.router)
app.include_router(player.router)
app.include_router(public.router)
app.include_router(web_routes.router)
app.mount("/static", StaticFiles(directory=Path(__file__).resolve().parent / "static"), name="static")
