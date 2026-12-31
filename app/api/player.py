"""Player-facing API: game browsing (every RUNNING game, with this
team's own solved/total), per-game challenge list and scoreboard,
instance start/renew/stop (talks to the real orchestrator via
orchestrator_client.py, through services/instances.py), and flag
submission (pure local DB -- see services/submissions.py)."""
import time

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import boxes_catalog, config, models, schemas, security
from ..services import games as games_service
from ..services import instances as instances_service
from ..services import scoreboard as scoreboard_service
from ..services import settings as settings_service
from ..services import submissions as submissions_service

router = APIRouter(prefix="/api/player", tags=["player"])

# Per-team sliding window, same in-memory single-process pattern as
# api/auth.py's register/login limiters -- a team_id key instead of an
# IP, since this endpoint is already authenticated and several players
# on one team legitimately share an IP (and must share the budget).
_submit_attempts: dict[int, list[float]] = {}


def _check_submit_rate_limit(team_id: int) -> None:
    now = time.monotonic()
    window_start = now - config.SUBMIT_RATE_LIMIT_WINDOW_SECONDS
    attempts = [t for t in _submit_attempts.get(team_id, []) if t >= window_start]
    if len(attempts) >= config.SUBMIT_RATE_LIMIT_MAX_ATTEMPTS:
        raise HTTPException(status_code=429, detail="too many submissions, try again later")
    attempts.append(now)
    _submit_attempts[team_id] = attempts


def _solved_and_total(db: Session, team_id: int, game_id: int) -> tuple[int, int]:
    total = db.execute(
        select(func.count()).select_from(models.Challenge).where(models.Challenge.game_id == game_id)
    ).scalar_one()
    solved = db.execute(
        select(func.count())
        .select_from(models.Solve)
        .join(models.Challenge, models.Challenge.id == models.Solve.challenge_id)
        .where(models.Solve.team_id == team_id, models.Challenge.game_id == game_id)
    ).scalar_one()
    return solved, total


@router.get("/games", response_model=list[schemas.PlayerGameResponse])
def list_games(team: models.Team = Depends(security.current_team), db: Session = Depends(security.get_db)):
    games = games_service.get_running_games(db)
    result = []
    for game in games:
        solved, total = _solved_and_total(db, team.id, game.id)
        result.append(
            schemas.PlayerGameResponse(
                id=game.id,
                name=game.name,
                status=game.status,
                description=game.description,
                banner_url=settings_service.banner_url(game.banner_path),
                start_at=game.start_at,
                end_at=game.end_at,
                solved=solved,
                total=total,
            )
        )
    return result


def _get_running_game_or_404(db: Session, game_id: int) -> models.Game:
    game = db.get(models.Game, game_id)
    if game is None or game.status != models.GameStatus.RUNNING:
        raise HTTPException(status_code=404, detail="game not found or not running")
    return game


@router.get("/games/{game_id}/challenges", response_model=list[schemas.ChallengeWithSolveResponse])
def list_challenges(
    game_id: int, team: models.Team = Depends(security.current_team), db: Session = Depends(security.get_db)
):
    game = _get_running_game_or_404(db, game_id)
    hidden_box_ids = {
        row.box_id for row in db.execute(select(models.BoxDisplay).where(models.BoxDisplay.hidden)).scalars()
    }
    challenges = [
        c
        for c in db.execute(select(models.Challenge).where(models.Challenge.game_id == game.id)).scalars()
        if c.box_id not in hidden_box_ids
    ]
    solved_ids = {
        s.challenge_id
        for s in db.execute(select(models.Solve).where(models.Solve.team_id == team.id)).scalars()
    }
    return [
        schemas.ChallengeWithSolveResponse(
            id=c.id,
            game_id=c.game_id,
            box_id=c.box_id,
            flag_number=c.flag_number,
            title=c.title,
            points=c.points,
            description=c.description,
            solved=c.id in solved_ids,
            tier=boxes_catalog.get_box_tier(c.box_id),
            flag_prefix=game.flag_prefix,
        )
        for c in challenges
    ]


@router.get("/games/{game_id}/scoreboard", response_model=list[schemas.ScoreboardEntryResponse])
def scoreboard(
    game_id: int, team: models.Team = Depends(security.current_team), db: Session = Depends(security.get_db)
):
    game = _get_running_game_or_404(db, game_id)
    return scoreboard_service.compute_scoreboard(db, game.id)


@router.get("/instances", response_model=list[schemas.TeamInstanceResponse])
def list_instances(team: models.Team = Depends(security.current_team), db: Session = Depends(security.get_db)):
    return instances_service.list_team_instances(db, team.id)


@router.post("/instances", response_model=schemas.TeamInstanceResponse)
def start_instance(
    req: schemas.StartInstanceRequest,
    team: models.Team = Depends(security.current_team),
    db: Session = Depends(security.get_db),
):
    if not boxes_catalog.is_known_box_id(req.box_id):
        raise HTTPException(status_code=404, detail="unknown box_id")
    if settings_service.is_box_hidden(db, req.box_id):
        raise HTTPException(status_code=404, detail="unknown box_id")
    if not games_service.is_box_in_running_game(db, req.box_id):
        raise HTTPException(status_code=404, detail="unknown box_id")
    try:
        return instances_service.start_instance(db, team, req.box_id)
    except instances_service.InstanceServiceError as e:
        raise HTTPException(status_code=e.status_code, detail=e.detail) from e


@router.post("/instances/{box_id}/renew", response_model=schemas.TeamInstanceResponse)
def renew_instance(
    box_id: str,
    req: schemas.RenewInstanceRequest,
    team: models.Team = Depends(security.current_team),
    db: Session = Depends(security.get_db),
):
    try:
        return instances_service.renew_instance(db, team, box_id, req.extra_minutes)
    except instances_service.InstanceServiceError as e:
        raise HTTPException(status_code=e.status_code, detail=e.detail) from e


@router.delete("/instances/{box_id}", status_code=204)
def stop_instance(
    box_id: str, team: models.Team = Depends(security.current_team), db: Session = Depends(security.get_db)
):
    try:
        instances_service.stop_instance(db, team, box_id)
    except instances_service.InstanceServiceError as e:
        raise HTTPException(status_code=e.status_code, detail=e.detail) from e


@router.post("/submissions", response_model=schemas.SubmissionResult)
def submit(
    req: schemas.SubmissionRequest,
    team: models.Team = Depends(security.current_team),
    db: Session = Depends(security.get_db),
):
    _check_submit_rate_limit(team.id)
    challenge = db.get(models.Challenge, req.challenge_id)
    if challenge is None:
        raise HTTPException(status_code=404, detail="challenge not found")
    game = db.get(models.Game, challenge.game_id)
    if game is None or game.status != models.GameStatus.RUNNING:
        raise HTTPException(status_code=403, detail="game is not running")
    try:
        correct = submissions_service.submit_flag(db, team, challenge, req.value)
    except submissions_service.SubmissionServiceError as e:
        raise HTTPException(status_code=e.status_code, detail=e.detail) from e
    return schemas.SubmissionResult(correct=correct)
