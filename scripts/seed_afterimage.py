#!/usr/bin/env python3
"""Creates the Game + Challenge rows for "Afterimage" -- the 8-tier
DFIR/digital-forensics game (see ctf-orchestrator's own boxes-src/
and orchestrator/boxes/specs/ for the actual box content) in this
platform's own database.

Same pattern as seed_new_games.py / seed_new_games2.py: idempotent,
re-running this skips any game that already exists by name, and
skips any (box_id, flag_number) that already has a Challenge row in
that game -- safe to run again after a partial run. The game is
created in DRAFT status, never started automatically; starting a
game (making it live for players) is a separate, explicit admin
action (POST /api/admin/games/{id}/start) -- deliberately NOT done
by this script.

Afterimage is pure artifact analysis: every box hands players a
forensic artifact (disk image, browser profile, Windows event log,
Linux auth log, PE sample, process memory snapshot, cross-source
timeline, or multi-artifact capstone) to analyse -- there is no live
target anywhere in this game, so every flag title below reflects
where that flag sits in the artifact, not an exploitation step.

Run from anywhere: python3 scripts/seed_afterimage.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from _game_seed_lib import seed_game  # noqa: E402
from app import models  # noqa: E402

AFTERIMAGE_BOXES = {
    "afterimage-noob-slackspace": ("noob", [
        "Boot Sector Recon", "Volume Label Mismatch", "Deleted Directory Entry",
        "Slack Space Fragment", "Hidden File Attribute", "FAT Chain Recovery",
        "Orphaned Cluster", "Truncated File Recovery", "Root Directory Timestamp",
        "Final Recovered Fragment",
    ]),
    "afterimage-beginner-browserprint": ("beginner", [
        "Pastebin Visit URL", "SSO Callback Token", "Download Target Filename",
        "Download Referrer", "Stolen Payroll Cookie", "Stolen Admin Cookie",
        "Typed URL Title", "Form Submission Query", "Most Recent Visit",
        "Keyword Search Term",
    ]),
    "afterimage-intermediate-eventlog": ("intermediate", [
        "First Failed Logon", "Threshold Alert", "Compromised Account",
        "Privilege Use", "Reconnaissance Command", "Lateral Movement",
        "Persistence Service Install", "Privilege Use (Second Host)",
        "Audit Log Cleared", "Final Event",
    ]),
    "afterimage-veteran-authlog": ("veteran", [
        "First Failed SSH Login", "Threshold Note", "Compromised Account Login",
        "Sudo Privilege Escalation", "Payload Download URL", "Payload Made Executable",
        "First Cron Persistence", "Second Cron Persistence (@reboot)",
        "New SSH Key Persistence", "History Cleared",
    ]),
    "afterimage-expert-malwaretriage": ("expert", [
        "Mutex Name", "Primary C2 URL Token", "Dropped File Name",
        "Persistence Run Key Value", "User-Agent Suffix", "S3 Exfil Path",
        "Campaign ID", "Debug PDB Path Note", "XOR'd Config Blob (Key A)",
        "XOR'd Config Blob (Key B)",
    ]),
    "afterimage-master-memdump": ("master", [
        "Global Data Buffer A", "Global Data Buffer B", "Heap Credential Cache 1",
        "Heap Credential Cache 2", "Heap Credential Cache 3", "Stack Buffer (Deepest Frame)",
        "Environment Variable Token", "Stack Buffer (Shallow Frame)",
        "XOR'd Heap Blob (Key A)", "XOR'd Heap Blob (Key B)",
    ]),
    "afterimage-legendary-timeline": ("legendary", [
        "Recon Request", "SQLi Probe", "Webshell Upload",
        "Webshell File (Matching mtime)", "Webshell Execution", "Brute-Force Start (Matching IP)",
        "Compromise (Matching Timestamp)", "Privilege Escalation", "Persistence (New SSH Key)",
        "Second Persistence Artifact (Matching ctime)",
    ]),
    "afterimage-god-fullcase": ("god", [
        "Recovered Deleted File", "Forensic Notes / XOR Key", "Memory Global Buffer",
        "Memory Heap Buffer / C2 IP Clue", "Decoy HTTP Request 1", "Decoy HTTP Request 2",
        "Application Log Session", "Application Log Job", "Real Exfil Request Path",
        "Decrypted Exfil Payload (Capstone)",
    ]),
}


def main():
    models.init_db()
    db = models.get_session()
    try:
        seed_game(db, "Afterimage", AFTERIMAGE_BOXES)
    finally:
        db.close()


if __name__ == "__main__":
    main()
