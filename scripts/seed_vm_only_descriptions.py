#!/usr/bin/env python3
"""Sets the player-facing BoxDisplay.description for every box that has
no Docker instance at all -- a Windows container can't run on this
platform's Linux-only orchestrator fleet (containers share the host
kernel), and even a Windows host couldn't help here since the exploit
needs a real interactive GUI login screen, which no container
technology provides. Confirmed to be exactly one box across the whole
catalog so far: bonus-winlogin-bypass.

Idempotent: always sets the description to the current wording below,
same spirit as seed_greybox_descriptions.py. Safe to re-run; an admin
can still freely edit this afterward via the admin UI, which simply
overwrites BoxDisplay.description again.

Run from anywhere: python3 scripts/seed_vm_only_descriptions.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import models, schemas  # noqa: E402
from app.services import settings as settings_service  # noqa: E402

VM_ONLY_DESCRIPTIONS = {
    "bonus-winlogin-bypass": (
        "VM-only box, no Docker instance. Download the OVA (split into 3 parts + "
        "SHA256SUMS) from: https://github.com/A3lxq/bonus-winlogin-bypass/releases/tag/v1.0.0 "
        "-- reassemble with: cat *.part > winlogin-bypass-ctf.ova, then verify with "
        "sha256sum -c SHA256SUMS. Import the .ova into your own hypervisor: VirtualBox, "
        "VMware Workstation/Player, QEMU, or Windows's built-in Hyper-V. Boot it and "
        "start from flag 1 -- the full walkthrough is in the repo (LIVE-WALKTHROUGH.md) if you get stuck."
    ),
}


def main():
    models.init_db()
    db = models.get_session()
    try:
        for box_id, description in VM_ONLY_DESCRIPTIONS.items():
            settings_service.update_box_display(db, box_id, schemas.BoxDisplayUpdateRequest(description=description))
            print(f"Set description for {box_id!r}.")
    finally:
        db.close()


if __name__ == "__main__":
    main()
