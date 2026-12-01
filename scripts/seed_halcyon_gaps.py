#!/usr/bin/env python3
"""Fills in the missing Challenge rows for "The Halcyon Protocol" --
the original 8-tier game plus its 2 bonus boxes. The live platform.db
this was written against had only bonus-apex-cyber-defense's 4
challenges seeded; the other 7 original-tier boxes and
bonus-forgotten-administrator had zero Challenge rows at all, a gap
from before the two new games (Domain Zero Directory / Cloudbreak
Pipeline) existed. This reuses the SAME idempotent seed_game() helper
those use (scripts/_game_seed_lib.py) against the EXISTING "The
Halcyon Protocol" Game row by name -- it does not create a second
game, and skips any (box_id, flag_number) that already has a row
(bonus-apex-cyber-defense's existing 4 challenges are left untouched).

Run from anywhere: python3 scripts/seed_halcyon_gaps.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from _game_seed_lib import seed_game  # noqa: E402
from app import models  # noqa: E402

# box_id -> (tier, [10 titles, flags 1..10]) -- titles grounded in each
# box's own real source (boxes-src/<box_id>/docker/...), not generic.
HALCYON_BOXES = {
    "noob-orientation-server": ("noob", [
        "Homepage Recon", "Robots.txt Hint", "Anonymous FTP Flag", "Base64 Notes",
        "ROT13 Cipher", "Password-Protected Zip", "MD5 Hash Crack", "SSH Foothold",
        "Sudo Misconfig Hint", "Root Flag",
    ]),
    "beginner-reading-room": ("beginner", [
        "Site Recon", "Weak Login Bypass", "Admin View via Dev Tools", "Backup File Leak",
        "SQL Injection Auth Bypass", "SQLi Secret Note", "RCE Proof-of-Concept",
        "Steganography Secret", "Credential Reuse SSH", "Root Flag",
    ]),
    "intermediate-portside": ("intermediate", [
        "Page Comment Recon", "Manifest ID Leak", "JWT Token Decode", "JWT Signature Forge",
        "LFI Config Leak", "SSRF Status Check", "Command Injection RCE",
        "PCAP Credential Recovery", "SSH User Shell", "Root Flag",
    ]),
    "veteran-aftermath": ("veteran", [
        "Evidence Drop Recon", "SSH Auth Log Reference", "Admin Export Token Log",
        "HTML Export Comment", "Log Entry Flag", "Monitor Agent Token",
        "PCAP/Memory Analysis", "SSH Pivot Shell", "Sudo NOPASSWD Checkpoint",
        "Dossier Decrypt (Root)",
    ]),
    "master-two-offices": ("master", [
        "Frontdesk Recon", "Frontdesk Login", "XXE Secret Read", "Clerk Credential (XXE)",
        "PATH-Hijack Privesc", "Backoffice Pivot (Docker DNS)", "Pickle Deserialization RCE",
        "SUID find Privesc", "Backoffice Root Secret", "Final Fragment Decrypt (Root)",
    ]),
    "expert-the-annex": ("expert", [
        "Gateway Recon", "Gateway Login", "SSTI RCE Secret", "LDAP Anonymous Enum",
        "LDAP Credential Found", "Fileserver SSH Banner", "SSH User Shell",
        "Writable /etc/passwd Privesc", "Post-Privesc Audit Note", "Dossier Decrypt (Root)",
    ]),
    "legendary-ferrymans-relay": ("legendary", [
        "Web Recon", "SSH Login Welcome", "relay-client VERSION", "relay-client STATUS",
        "relay-client RUN (RCE)", "Vault Container Escape 1", "Vault Container Escape 2",
        "Sibling Container Compromise", "Fresh Container Host Secrets", "Dossier Decrypt (Root)",
    ]),
    "god-the-ferryman": ("god", [
        "Portal Recon", "JWT Guest Token", "SQLi Admin Bypass", "Base64+XOR Puzzle",
        "SSRF Waystation Pivot", "Waystation RCE Secret", "SSH Traveler Shell",
        "Sudo NOPASSWD Root Flag", "Ferryman Notes", "Dossier Decrypt (3-Fragment Finale)",
    ]),
}

# Only 5 real flags, not 10 -- see BoxCatalogEntry's own max_flag_number
# for this box_id.
BONUS_BOXES = {
    "bonus-forgotten-administrator": ("bonus", [
        "Changelog OSINT", "EXIF Metadata Leak", "Git History Passphrase",
        "Web IDOR Admin Leak", "Root Flag (Cron Privesc)",
    ]),
}


def main():
    models.init_db()
    db = models.get_session()
    try:
        seed_game(db, "The Halcyon Protocol", HALCYON_BOXES)
        seed_game(db, "The Halcyon Protocol", BONUS_BOXES)
    finally:
        db.close()


if __name__ == "__main__":
    main()
