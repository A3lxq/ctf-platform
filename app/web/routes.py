from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

from .. import boxes_catalog, security

router = APIRouter(tags=["web"])
templates = Jinja2Templates(directory="app/templates")


@router.get("/", response_class=HTMLResponse)
def index(request: Request):
    return templates.TemplateResponse(request, "index.html", {})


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
        (box_id, boxes_catalog.BOXES[box_id].display_name) for box_id in boxes_catalog.box_ids_sorted_by_tier()
    ]
    return templates.TemplateResponse(request, "admin/games.html", {"box_tiers": box_tiers})
