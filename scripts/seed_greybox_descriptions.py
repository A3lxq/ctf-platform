#!/usr/bin/env python3
"""Sets the player-facing BoxDisplay.description for every box whose
challenge is a genuine grey-box exercise -- one where the box itself
hands players a starting credential as part of its own design, not
something they're meant to discover. Confirmed (by reading
player-material/instructor-material docs, the seed credential, and the
box's own test suite) to be exactly one box across the whole catalog:
bonus-forgotten-administrator. A second candidate
(domainzero-god-pipeline) has an exposed credential too, but it's a
black-box design bug there, not grey-box methodology -- explicitly
left alone per the project owner's own classification.

Idempotent: always sets the description to the current wording below,
same spirit as split_bonus_game.py's BONUS_BOXES being "the single
source of truth" for its own seeded content. Safe to re-run; an admin
can still freely edit this afterward via the admin UI, which simply
overwrites BoxDisplay.description again.

Run from anywhere: python3 scripts/seed_greybox_descriptions.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import models, schemas  # noqa: E402
from app.services import settings as settings_service  # noqa: E402

GREYBOX_DESCRIPTIONS = {
    "bonus-forgotten-administrator": (
        "Grey-box start: you're handed a low-privilege web login -- "
        "john / Summer2019! -- as your foothold. Everything past that "
        "is yours to find."
    ),
}


def main():
    models.init_db()
    db = models.get_session()
    try:
        for box_id, description in GREYBOX_DESCRIPTIONS.items():
            settings_service.update_box_display(
                db, box_id, schemas.BoxDisplayUpdateRequest(description=description)
            )
            print(f"Set description for {box_id!r}.")
    finally:
        db.close()


if __name__ == "__main__":
    main()
