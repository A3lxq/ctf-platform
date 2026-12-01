from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import models
from . import instances as instances_service


class GameServiceError(Exception):
    pass


def get_running_games(db: Session) -> list[models.Game]:
    return list(db.execute(select(models.Game).where(models.Game.status == models.GameStatus.RUNNING)).scalars())


def create_game(db: Session, name: str, start_at=None, end_at=None, description: str | None = None) -> models.Game:
    game = models.Game(name=name, start_at=start_at, end_at=end_at, description=description)
    db.add(game)
    db.commit()
    db.refresh(game)
    return game


def update_game(db: Session, game: models.Game, name: str | None, description: str | None) -> models.Game:
    if name is not None:
        game.name = name
    if description is not None:
        game.description = description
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
