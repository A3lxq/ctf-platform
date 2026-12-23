#!/usr/bin/env python3
"""Flips "Crateline", "Farwatch", "Pocketglass", "Ledgerfall",
"Ridgeline", and "Coreburn" from DRAFT to RUNNING -- the one explicit
admin action every seed_new_games*.py script's own docstring says is
deliberately NOT automatic. Safe to run here because all six have now
each individually cleared their own full live-exploitation
verification sweep (every box built, tested by genuinely exploiting
it -- never reading flags off disk -- pushed, and wired into both
ctf-orchestrator and this platform's box catalog), plus this
platform's own full regression suite (tests/test_phase_*.py) passed
clean against them.

Idempotent: a game already RUNNING (or ENDED) is left alone and
reported as skipped, so re-running this is always safe.

Run from anywhere: python3 scripts/start_verified_games.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import models  # noqa: E402
from app.services import games as games_service  # noqa: E402

VERIFIED_GAME_NAMES = [
    "Crateline",
    "Farwatch",
    "Pocketglass",
    "Ledgerfall",
    "Ridgeline",
    "Coreburn",
]

if __name__ == "__main__":
    db = models.SessionLocal()
    try:
        for name in VERIFIED_GAME_NAMES:
            game = db.query(models.Game).filter(models.Game.name == name).one_or_none()
            if game is None:
                print(f"  (skip) {name}: no Game row yet -- run its seed_*.py script first")
                continue
            if game.status != models.GameStatus.DRAFT:
                print(f"  (skip) {name}: already {game.status.name}")
                continue
            games_service.start_game(db, game)
            print(f"  started {name} (id={game.id}) -> RUNNING")
    finally:
        db.close()
