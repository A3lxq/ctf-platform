#!/usr/bin/env python3
"""Creates the Game + Challenge rows for "Crateline" and "Farwatch" --
two brand-new 8-tier games (see NEXT-7-GAMES-PLAN.md), only one box
each built so far. This is a checkpoint seed so the single completed
box of each can be live-tested through the real orchestrator while
the rest of each game's build is paused; re-run once more boxes land.

Same idempotent pattern as seed_new_games.py / seed_new_games2.py.
Both games are created in DRAFT status -- starting them (making them
live for players) is a separate, explicit admin action.

Run from anywhere: python3 scripts/seed_new_games3.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from _game_seed_lib import seed_game  # noqa: E402
from app import models  # noqa: E402

CRATELINE_BOXES = {
    "crateline-noob-confusion": ("noob", [
        "Dashboard Recon", "Registry Config Leak", "Dependency-Confusion Publish",
        "CI Install-Hook RCE Proof", "Deploy Credential Leak", "SSH Foothold",
        "Sudo pip3 Hint", "CI Audit Log", "Root Decommission Note", "Root Compromise",
    ]),
}

FARWATCH_BOXES = {
    "farwatch-noob-scanalert": ("noob", [
        "Log Line Count", "Heaviest Source IP", "Heaviest IP's Port Count",
        "Widest-Scanning IP", "Scanner's Port Count", "Scanner's First Contact",
        "Scanner's Last Contact", "Scanner's One Allowed Port",
        "Benign Heavy Client Confirmed", "Attacker Identification",
    ]),
}

if __name__ == "__main__":
    db = models.SessionLocal()
    try:
        seed_game(db, "Crateline", CRATELINE_BOXES)
        seed_game(db, "Farwatch", FARWATCH_BOXES)
        db.commit()
    finally:
        db.close()
