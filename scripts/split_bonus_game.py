#!/usr/bin/env python3
"""Splits the "bonus"-tier boxes (bonus-forgotten-administrator,
bonus-apex-cyber-defense, bonus-winlogin-bypass) out of "The Halcyon
Protocol" into their own dedicated game, "Bonus Crossovers". The first
two are genuine crossovers from standalone fictional universes that
were never part of Halcyon's own 8-tier ladder (see boxes_catalog.py's
own comments on each box) -- clubbing them into Halcyon's challenge
list and scoreboard was always an artifact of how seed_halcyon_gaps.py
happened to seed them, not a real narrative or scoring relationship.
bonus-winlogin-bypass was filed under this same game from the start
(see its own repo's README) -- it was never seeded under Halcyon at
all, so for it this script only ever takes the "create fresh" path,
never the "move" path.

Idempotent and safe to run on either a fresh database or one that
already ran the old seed_halcyon_gaps.py (which created these
Challenge rows directly under "The Halcyon Protocol"):

- If a bonus box's Challenge row already exists under "The Halcyon
  Protocol", it's MOVED (game_id updated in place, same Challenge.id)
  to "Bonus Crossovers" -- this preserves any existing Solve rows and
  their team's score history, rather than deleting and recreating.
- If no such row exists anywhere yet, a fresh one is created directly
  under "Bonus Crossovers".

The bonus game itself is found by what it HOLDS (an existing Challenge
row for one of these box_ids, in any game other than Halcyon), not by
matching the name "Bonus Crossovers" -- an admin renaming that game
(fully supported) would otherwise make a name-based lookup fail on the
next run and silently create a second, duplicate game with a fresh
set of 9 challenges. Confirmed as a real bug after a rename, not a
hypothetical one -- this script runs unconditionally on every
quickstart.sh invocation.

Run from anywhere: python3 scripts/split_bonus_game.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import select  # noqa: E402

from app import models  # noqa: E402
from app.services import games as games_service  # noqa: E402

BONUS_GAME_NAME = "Bonus Crossovers"
BONUS_GAME_DESCRIPTION = (
    "Standalone crossovers from outside The Halcyon Protocol's own "
    "universe -- The Forgotten Administrator (Synnefo Academy), Apex "
    "Cyber Defense (a corporate pentesting exam), and Windows Login "
    "Bypass (the platform's one VM-only box, played locally from a "
    "GitHub release OVA). None occupies a rung on Halcyon's 8-tier "
    "ladder; they're scored here on their own."
)
HALCYON_GAME_NAME = "The Halcyon Protocol"

# box_id -> (tier, [titles]) -- same content seed_halcyon_gaps.py already
# used for the first two boxes, kept here as the single source of truth
# now that they're seeded under their own game instead. bonus-winlogin-
# bypass's titles follow its own repo's README "The 10 flags" list.
BONUS_BOXES = {
    "bonus-forgotten-administrator": ("bonus", [
        "Changelog OSINT", "EXIF Metadata Leak", "Git History Passphrase",
        "Web IDOR Admin Leak", "Root Flag (Cron Privesc)",
    ]),
    "bonus-apex-cyber-defense": ("bonus", [
        "Web Recon", "SSH User Shell", "FTP Flag Drop", "Root Compromise",
    ]),
    "bonus-winlogin-bypass": ("bonus", [
        "Recovery Environment Access", "Accessibility Binary Swap",
        "SYSTEM Shell at the Login Screen", "New Local Administrator",
        "Original User's Desktop Read", "SAM/SYSTEM Hive Dump",
        "Offline Hash Crack", "Unquoted Service Path Privesc",
        "DPAPI Secret Recovery", "Full Chain Compromise",
    ]),
}


def main():
    models.init_db()
    db = models.get_session()
    try:
        halcyon_game = db.execute(
            select(models.Game).where(models.Game.name == HALCYON_GAME_NAME)
        ).scalar_one_or_none()

        # Find the bonus game by what it actually HOLDS (a challenge row
        # for one of the bonus box_ids, in some game other than Halcyon),
        # not by its current name -- an admin renaming "Bonus Crossovers"
        # (a fully supported action) would otherwise make this match
        # fail on the next run and silently create a brand-new duplicate
        # game with a fresh set of 9 challenges, confirmed as a real bug
        # a renamed game hit in practice, not a hypothetical one.
        bonus_box_ids = list(BONUS_BOXES.keys())
        existing_challenge = db.execute(
            select(models.Challenge)
            .join(models.Game, models.Game.id == models.Challenge.game_id)
            .where(
                models.Challenge.box_id.in_(bonus_box_ids),
                models.Game.name != HALCYON_GAME_NAME,
            )
        ).scalars().first()

        if existing_challenge is not None:
            bonus_game = db.get(models.Game, existing_challenge.game_id)
            print(f"Found existing bonus game {bonus_game.name!r} (id={bonus_game.id}), reusing it.")
        else:
            bonus_game = games_service.create_game(db, BONUS_GAME_NAME, description=BONUS_GAME_DESCRIPTION)
            print(f"Created game {BONUS_GAME_NAME!r} (id={bonus_game.id}).")

        moved, created, skipped = 0, 0, 0
        for box_id, (tier, titles) in BONUS_BOXES.items():
            for flag_number, title in enumerate(titles, start=1):
                points = 25  # flat, same convention this box's challenges already used

                already_in_bonus = db.execute(
                    select(models.Challenge).where(
                        models.Challenge.game_id == bonus_game.id,
                        models.Challenge.box_id == box_id,
                        models.Challenge.flag_number == flag_number,
                    )
                ).scalar_one_or_none()
                if already_in_bonus is not None:
                    skipped += 1
                    continue

                stray = None
                if halcyon_game is not None:
                    stray = db.execute(
                        select(models.Challenge).where(
                            models.Challenge.game_id == halcyon_game.id,
                            models.Challenge.box_id == box_id,
                            models.Challenge.flag_number == flag_number,
                        )
                    ).scalar_one_or_none()

                if stray is not None:
                    stray.game_id = bonus_game.id
                    db.commit()
                    moved += 1
                else:
                    db.add(models.Challenge(
                        game_id=bonus_game.id, box_id=box_id, flag_number=flag_number,
                        title=title, points=points, description=None,
                    ))
                    db.commit()
                    created += 1

        print(f"  {moved} challenges moved from {HALCYON_GAME_NAME!r}, {created} created fresh, {skipped} already in place.")
    finally:
        db.close()


if __name__ == "__main__":
    main()
