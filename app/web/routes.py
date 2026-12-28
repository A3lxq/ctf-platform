from pathlib import Path

from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from .. import boxes_catalog, security
from ..services import settings as settings_service

router = APIRouter(tags=["web"])
templates = Jinja2Templates(directory=Path(__file__).resolve().parent.parent / "templates")


@router.get("/", response_class=HTMLResponse)
def index(request: Request, db: Session = Depends(security.get_db)):
    # The page's own content is still rendered client-side (fetches
    # /api/settings itself, same as every other page) -- this lookup
    # exists only so a shared link's OG preview card shows the real,
    # admin-configured event name/description instead of a hardcoded
    # default, which a social-media crawler (no JS) would otherwise see.
    event = settings_service.get_event_settings(db)
    return templates.TemplateResponse(
        request, "index.html",
        {"og_name": event.name, "og_description": event.description, "og_banner_url": settings_service.banner_url(event.banner_path)},
    )


@router.get("/register", response_class=HTMLResponse)
def register_page(request: Request):
    return templates.TemplateResponse(request, "register.html", {"form_token": security.make_form_token()})


@router.get("/login", response_class=HTMLResponse)
def login_page(request: Request):
    return templates.TemplateResponse(request, "login.html", {})


@router.get("/admin/login", response_class=HTMLResponse)
def admin_login_page(request: Request):
    return templates.TemplateResponse(request, "admin/login.html", {})


@router.get("/games", response_class=HTMLResponse)
def games_page(request: Request):
    return templates.TemplateResponse(request, "games_list.html", {})


@router.get("/games/{game_id}/challenges", response_class=HTMLResponse)
def challenges_page(request: Request, game_id: int):
    return templates.TemplateResponse(request, "challenges.html", {"game_id": game_id})


@router.get("/scoreboards", response_class=HTMLResponse)
def scoreboards_page(request: Request):
    """One page for every running game's standings, for players AND
    admins alike (previously a per-game page that only ever worked for
    a team session, duplicated yet again as an embedded section on
    both /games and the admin dashboard) -- it renders from
    /api/public/scoreboards, which needs no session at all, so there's
    nothing left to gate here."""
    return templates.TemplateResponse(request, "scoreboards.html", {})


@router.get("/admin/games", response_class=HTMLResponse)
def admin_games_page(request: Request):
    box_tiers = [
        (box_id, boxes_catalog.get_box_display_name(box_id)) for box_id in boxes_catalog.all_box_ids_sorted_by_tier()
    ]
    return templates.TemplateResponse(request, "admin/games.html", {"box_tiers": box_tiers})
