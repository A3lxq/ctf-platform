"""Shared helpers for the one-off scripts/seed_*.py scripts -- creating
or extending a Game's Challenge rows idempotently, directly against
this platform's own DB via its service-layer functions (the same
validation/business logic the admin HTTP API runs, just without
needing a live admin session)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import select

from app import models
from app.services import challenges as challenges_service
from app.services import games as games_service

TIER_INDEX = {
    "noob": 0, "beginner": 1, "intermediate": 2, "veteran": 3,
    "master": 4, "expert": 5, "legendary": 6, "god": 7,
}


def points_for(tier: str, flag_number: int) -> int:
    """Static per-challenge points, climbing with both tier and flag
    number within a box -- Noob flag 1 = 60, God flag 10 = 500. Not
    used for "bonus"-tier boxes, which follow this platform's own
    existing flat-25-points-per-flag precedent instead (see
    bonus-apex-cyber-defense's already-seeded challenges)."""
    idx = TIER_INDEX[tier]
    return (idx + 1) * 50 + flag_number * 10


def seed_game(db, name: str, boxes: dict) -> None:
    """boxes: box_id -> (tier, [titles]). "bonus" tier gets a flat 25
    points per flag; every other tier uses points_for(). Idempotent:
    reuses an existing Game row by exact name match, and skips any
    (box_id, flag_number) that already has a Challenge row."""
    existing = db.execute(select(models.Game).where(models.Game.name == name)).scalar_one_or_none()
    if existing is not None:
        game = existing
        print(f"Game {name!r} already exists (id={game.id}), reusing it.")
    else:
        game = games_service.create_game(db, name)
        print(f"Created game {name!r} (id={game.id}).")

    created, skipped = 0, 0
    for box_id, (tier, titles) in boxes.items():
        for flag_number, title in enumerate(titles, start=1):
            points = 25 if tier == "bonus" else points_for(tier, flag_number)
            try:
                challenges_service.create_challenge(db, game, box_id, flag_number, title, points, None)
                created += 1
            except challenges_service.ChallengeServiceError:
                skipped += 1
    print(f"  {created} challenges created, {skipped} already existed.")
