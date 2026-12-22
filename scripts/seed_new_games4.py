#!/usr/bin/env python3
"""Creates/extends the Game + Challenge rows for "Coreburn" -- the
8-tier binary-exploitation/pwn ladder (see NEXT-7-GAMES-PLAN.md).
Unlike seed_new_games.py/2/3 (one run, all boxes already built), this
one is built up INCREMENTALLY: COREBURN_BOXES gains one entry per
tier as each box is built/tested/pushed/wired, and this script is
re-run after each addition. seed_game() is idempotent (reuses the
existing Game row, skips any (box_id, flag_number) that already has a
Challenge row), so re-running it as the dict grows is always safe.

Every tier shares the same 10-flag shape (recon -> strings leak ->
exploit-technique checkpoint -> exploit-confirmed shell -> OS-foothold
chain), so the titles below are intentionally identical across tiers
-- what differs tier to tier is the compiled binary and mitigation
set behind flags 3/4, not the observable challenge shape.

The Game is created in DRAFT status (games_service.create_game's own
default) and MUST stay that way until all 8 tiers are built, tested,
and wired -- starting it is a separate, explicit admin action.

Run from anywhere: python3 scripts/seed_new_games4.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from _game_seed_lib import seed_game  # noqa: E402
from app import models  # noqa: E402

COREBURN_TITLES = [
    "Banner Recon", "Binary Strings Leak", "RIP Control Checkpoint",
    "Exploit Shell Confirmed", "User Flag", "Privesc Notes",
    "SUID Discovery Token", "Escalated Access", "Root Audit Log", "Root Flag",
]

COREBURN_BOXES = {
    "coreburn-noob-shellcode": ("noob", COREBURN_TITLES),
    "coreburn-beginner-retlibc": ("beginner", COREBURN_TITLES),
    "coreburn-intermediate-formatleak": ("intermediate", COREBURN_TITLES),
    "coreburn-veteran-infoleak": ("veteran", COREBURN_TITLES),
    "coreburn-master-heapshift": ("master", COREBURN_TITLES),
    "coreburn-expert-useafterfree": ("expert", COREBURN_TITLES),
    "coreburn-legendary-tcachepoison": ("legendary", COREBURN_TITLES),
    "coreburn-god-allhardened": ("god", COREBURN_TITLES),
}

if __name__ == "__main__":
    db = models.SessionLocal()
    try:
        seed_game(db, "Coreburn", COREBURN_BOXES)
        db.commit()
    finally:
        db.close()
