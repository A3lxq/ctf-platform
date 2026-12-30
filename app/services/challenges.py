from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from .. import boxes_catalog, models


class ChallengeServiceError(Exception):
    pass


def create_challenge(
    db: Session, game: models.Game, box_id: str, flag_number: int, title: str, points: int, description: str | None
) -> models.Challenge:
    if not boxes_catalog.is_known_box_id(box_id):
        raise ChallengeServiceError(f"unknown box_id {box_id!r} -- not in the orchestrator's box catalog")
    if box_id in boxes_catalog.BOXES and flag_number > boxes_catalog.BOXES[box_id].max_flag_number:
        raise ChallengeServiceError(
            f"flag_number {flag_number} exceeds {box_id}'s max_flag_number {boxes_catalog.BOXES[box_id].max_flag_number}"
        )

    existing = db.execute(
        select(models.Challenge).where(
            models.Challenge.game_id == game.id,
            models.Challenge.box_id == box_id,
            models.Challenge.flag_number == flag_number,
        )
    ).scalar_one_or_none()
    if existing is not None:
        raise ChallengeServiceError(f"a challenge for {box_id} flag {flag_number} already exists in this game")

    challenge = models.Challenge(
        game_id=game.id, box_id=box_id, flag_number=flag_number, title=title, points=points, description=description
    )
    db.add(challenge)
    db.commit()
    db.refresh(challenge)
    return challenge


def list_challenges(db: Session, game_id: int) -> list[models.Challenge]:
    return list(db.execute(select(models.Challenge).where(models.Challenge.game_id == game_id)).scalars())


def update_challenge(
    db: Session, challenge: models.Challenge, title: str, points: int, description: str | None
) -> models.Challenge:
    challenge.title = title
    challenge.points = points
    challenge.description = description
    db.commit()
    db.refresh(challenge)
    return challenge


def delete_challenge(db: Session, challenge: models.Challenge) -> None:
    # Deleting a challenge that's already been solved would silently
    # change every solving team's score (SUM(Challenge.points) JOIN
    # Solve) with no record of why -- block it rather than let that
    # happen invisibly mid-competition.
    has_solve = db.execute(
        select(models.Solve.id).where(models.Solve.challenge_id == challenge.id)
    ).scalar_one_or_none()
    if has_solve is not None:
        raise ChallengeServiceError("cannot delete a challenge that already has recorded solves")
    # SQLite FK enforcement is off in this app (see models.py/database
    # setup), so stale Submission/FlagShare rows wouldn't error --
    # they'd just orphan. Clean them up explicitly instead of leaving
    # dangling rows.
    db.execute(delete(models.FlagShare).where(models.FlagShare.challenge_id == challenge.id))
    db.execute(delete(models.Submission).where(models.Submission.challenge_id == challenge.id))
    db.delete(challenge)
    db.commit()
