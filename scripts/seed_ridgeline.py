#!/usr/bin/env python3
"""Creates the Game + Challenge rows for "Ridgeline" (the automotive/
embedded vehicle security 8-tier game -- see ctf-orchestrator's own
boxes-src/ and orchestrator/boxes/specs/ridgeline-*.yaml for the
actual box content) in this platform's own database.

Same pattern as seed_new_games2.py: idempotent, re-running this skips
any game that already exists by name, and skips any (box_id,
flag_number) that already has a Challenge row in that game -- safe to
run again after a partial run. Created in DRAFT status, never started
automatically; starting a game (making it live for players) is a
separate, explicit admin action (POST /api/admin/games/{id}/start).

Run from anywhere: python3 scripts/seed_ridgeline.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from _game_seed_lib import seed_game  # noqa: E402
from app import models  # noqa: E402

RIDGELINE_BOXES = {
    "ridgeline-noob-cansniff": ("noob", [
        "Heartbeat Recon 1", "Heartbeat Recon 2", "Heartbeat Recon 3",
        "Themed Broadcast A", "Themed Broadcast B", "Themed Broadcast C",
        "Themed Broadcast D", "Themed Broadcast E",
        "Signal Among Lookalikes", "Slow Drip Capture",
    ]),
    "ridgeline-beginner-caninject": ("beginner", [
        "Comfort Bus Recon 1", "Comfort Bus Recon 2", "Comfort Bus Recon 3",
        "Unauthenticated Action A1", "Unauthenticated Action A2",
        "Unauthenticated Action A3", "Unauthenticated Action A4",
        "Unauthenticated Action A5", "Unauthenticated Action A6",
        "Sequenced Final Action A7",
    ]),
    "ridgeline-intermediate-udsread": ("intermediate", [
        "UDS Bus Recon 1", "UDS Bus Recon 2", "UDS Bus Recon 3",
        "DID 0x1000 Read", "DID 0x1001 Read", "DID 0x1002 Read",
        "DID 0x1003 Read", "DID 0x1004 Read", "DID 0x1005 Read",
        "DID 0x1006 Read",
    ]),
    "ridgeline-veteran-seedkey": ("veteran", [
        "Comfort Bus Recon 1", "Comfort Bus Recon 2", "Comfort Bus Recon 3",
        "Diagnostic Log Leak", "DID 0x1001 Read (Unlocked)",
        "DID 0x1002 Read (Unlocked)", "DID 0x1003 Read (Unlocked)",
        "DID 0x1004 Read (Unlocked)", "DID 0x1005 Read (Unlocked)",
        "DID 0x1006 Read (Unlocked)",
    ]),
    "ridgeline-master-rollingcode": ("master", [
        "Fob Bus Recon 1", "Fob Bus Recon 2", "Fob Bus Recon 3",
        "Debug Log Announcement", "Unlock Replay", "Lock Replay",
        "Trunk Replay", "Disarm Replay", "Panic Replay",
        "Full Replay Confirmed",
    ]),
    "ridgeline-expert-firmwaredump": ("expert", [
        "Diagnostic Bus Recon 1", "Diagnostic Bus Recon 2", "Diagnostic Bus Recon 3",
        "RequestDownload Accepted", "Firmware String 1", "Firmware String 2",
        "Firmware String 3", "Firmware String 4", "Firmware String 5",
        "Backdoor Passcode Accepted",
    ]),
    "ridgeline-legendary-gatewaybypass": ("legendary", [
        "Comfort Bus Recon 1", "Comfort Bus Recon 2", "Comfort Bus Recon 3",
        "Infotainment Echo", "Filtering Gap Confirmed", "Interlock Disable",
        "Brake Release", "Steering Unlock", "Panic Override",
        "Full Override",
    ]),
    "ridgeline-god-enginestart": ("god", [
        "Comfort Bus Recon 1", "Comfort Bus Recon 2", "Comfort Bus Recon 3",
        "Fob Replay Unlock", "Second Replay Accepted", "Firmware String 1",
        "Firmware String 2", "Firmware String 3",
        "Backdoor Passcode -> Engine Running", "Engine Status Confirmed",
    ]),
}


def main():
    models.init_db()
    db = models.get_session()
    try:
        seed_game(db, "Ridgeline", RIDGELINE_BOXES)
    finally:
        db.close()


if __name__ == "__main__":
    main()
