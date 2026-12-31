from datetime import datetime, timezone

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from .. import models
from . import instances as instances_service


class GameServiceError(Exception):
    pass


def get_running_games(db: Session) -> list[models.Game]:
    return list(db.execute(select(models.Game).where(models.Game.status == models.GameStatus.RUNNING)).scalars())


def is_box_in_running_game(db: Session, box_id: str) -> bool:
    """A box_id isn't scoped to any one game at the orchestrator level
    (see boxes_catalog.is_known_box_id) -- without this check a player
    could start an instance for ANY known box regardless of whether its
    owning game is DRAFT/ENDED, pre-solving a not-yet-launched game's
    boxes for free and burning host resources on games never meant to
    go live. submit_flag's own game.status == RUNNING check (see
    api/player.py:submit) still blocks early score credit, but doesn't
    stop the instance from ever being provisioned in the first place."""
    return (
        db.execute(
            select(models.Challenge.id)
            .join(models.Game)
            .where(models.Challenge.box_id == box_id, models.Game.status == models.GameStatus.RUNNING)
            .limit(1)
        ).scalar_one_or_none()
        is not None
    )


def get_flag_prefix_for_box(db: Session, box_id: str) -> str:
    """Every box_id in practice belongs to exactly one game (enforced
    by convention, not a DB constraint -- see Challenge.box_id's own
    comment), so the first match is the right one. Falls back to the
    scheme's original prefix for a box not yet attached to any game's
    challenge list, rather than failing a start request over it."""
    prefix = db.execute(
        select(models.Game.flag_prefix).join(models.Challenge).where(models.Challenge.box_id == box_id).limit(1)
    ).scalar_one_or_none()
    return prefix or "HLC"


def create_game(
    db: Session,
    name: str,
    start_at=None,
    end_at=None,
    description: str | None = None,
    flag_prefix: str | None = None,
) -> models.Game:
    game = models.Game(name=name, start_at=start_at, end_at=end_at, description=description)
    if flag_prefix is not None:
        game.flag_prefix = flag_prefix
    db.add(game)
    db.commit()
    db.refresh(game)
    return game


def update_game(
    db: Session, game: models.Game, name: str | None, description: str | None, flag_prefix: str | None = None
) -> models.Game:
    if name is not None:
        game.name = name
    if description is not None:
        game.description = description
    if flag_prefix is not None:
        game.flag_prefix = flag_prefix
    db.commit()
    db.refresh(game)
    return game


def start_game(db: Session, game: models.Game) -> models.Game:
    """Multiple games may be RUNNING simultaneously -- no uniqueness
    check here any more (this project now hosts 3 real games side by
    side, and a player picks which one to play from /games)."""
    game.status = models.GameStatus.RUNNING
    db.commit()
    db.refresh(game)
    return game


def end_game(db: Session, game: models.Game) -> models.Game:
    """Flips status to ENDED, then sweeps up: DELETEs every
    still-non-DESTROYED TeamInstance (any team) for a box_id this game
    actually used, so nothing accumulates unbounded in the orchestrator
    after the event -- see services/instances.py's mass_teardown_for_game."""
    game.status = models.GameStatus.ENDED
    if game.end_at is None:
        game.end_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(game)
    instances_service.mass_teardown_for_game(db, game)
    db.refresh(game)
    return game


def delete_game(db: Session, game: models.Game) -> None:
    """Permanently deletes a game: every Challenge under it (via the
    model's own cascade="all, delete-orphan"), every Submission and
    Solve row scored against those challenges (no cascade defined for
    either -- deleted explicitly here first, or they'd either orphan
    or violate their own FK constraint), and tears down any instance
    still running for a box_id this game used first, same sweep
    end_game's own mass_teardown_for_game does, so nothing is left
    behind in the orchestrator. Irreversible -- the API layer gates
    this behind a type-the-name confirmation; this function itself
    does no further confirmation of its own."""
    instances_service.mass_teardown_for_game(db, game)
    challenge_ids = [
        row[0] for row in db.execute(select(models.Challenge.id).where(models.Challenge.game_id == game.id)).all()
    ]
    if challenge_ids:
        db.execute(delete(models.Solve).where(models.Solve.challenge_id.in_(challenge_ids)))
        db.execute(delete(models.FlagShare).where(models.FlagShare.challenge_id.in_(challenge_ids)))
        db.execute(delete(models.Submission).where(models.Submission.challenge_id.in_(challenge_ids)))
    db.delete(game)
    db.commit()
