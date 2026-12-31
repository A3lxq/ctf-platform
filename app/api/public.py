"""Public (no-auth), read-only endpoints for the one-time "fetch on
page load" pattern already established by /api/auth/me -- event
branding (name/description/banner) and per-box display info, both
shown on every page without requiring a team or admin session."""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from .. import schemas, security
from ..services import games as games_service
from ..services import scoreboard as scoreboard_service
from ..services import settings as settings_service

router = APIRouter(prefix="/api", tags=["public"])


@router.get("/settings", response_model=schemas.EventSettingsResponse)
def get_public_settings(db: Session = Depends(security.get_db)):
    row = settings_service.get_event_settings(db)
    return schemas.EventSettingsResponse(
        name=row.name, description=row.description, banner_url=settings_service.banner_url(row.banner_path)
    )


@router.get("/boxes-display/{box_id}", response_model=schemas.BoxDisplayResponse)
def get_public_box_display(box_id: str, db: Session = Depends(security.get_db)):
    data = settings_service.get_box_display(db, box_id)
    return schemas.BoxDisplayResponse(
        box_id=data["box_id"],
        display_name=data["display_name"],
        description=data["description"],
        banner_url=settings_service.banner_url(data["banner_path"]),
        # Omitting this let BoxDisplayResponse's schema default (False)
        # silently stand in for the real value -- this public, unauthed
        # read-model reported every box as not hidden regardless of the
        # actual admin setting. Confirmed live: PUT .../display
        # {"hidden": true} then GETting this endpoint still showed false.
        hidden=data["hidden"],
    )


@router.get("/public/scoreboards", response_model=list[schemas.PublicGameScoreboardResponse])
def get_public_scoreboards(db: Session = Depends(security.get_db)):
    """Every RUNNING game's own flat standings plus score-over-time
    graph data, no session required -- shown on the public landing
    page, the player's /games screen, and reused by the admin
    dashboard's own Scoreboard section for the graph half specifically
    (the flat table there already came from the admin-scoped endpoint;
    this is the same publicly-visible numbers either way)."""
    return [
        schemas.PublicGameScoreboardResponse(
            game_id=game.id,
            game_name=game.name,
            entries=scoreboard_service.compute_scoreboard(db, game.id),
            timeline=scoreboard_service.compute_timeline(db, game.id),
        )
        for game in games_service.get_running_games(db)
    ]
