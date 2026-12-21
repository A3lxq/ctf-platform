#!/usr/bin/env python3
"""Creates the Game + Challenge rows for "Pocketglass" (mobile
application security, the new 8-tier game -- see ctf-orchestrator's
own boxes-src/pocketglass-* and orchestrator/boxes/specs/pocketglass-*
for the actual box content) in this platform's own database.

Same pattern as seed_new_games.py/seed_new_games2.py: idempotent,
re-running this skips the game if it already exists by name, and
skips any (box_id, flag_number) that already has a Challenge row.
Created in DRAFT status -- starting it live is a separate, explicit
admin action (POST /api/admin/games/{id}/start).

Run from anywhere: python3 scripts/seed_pocketglass.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from _game_seed_lib import seed_game  # noqa: E402
from app import models  # noqa: E402

POCKETGLASS_BOXES = {
    "pocketglass-noob-firstboot": ("noob", [
        "Backend Recon", "Balance Lookup via Leaked Key", "Transactions via Leaked Key",
        "Profile via Leaked Key", "Second Token Hint", "Admin Token Confirmed",
        "Admin User List", "Admin Single-User Lookup", "Vault Seed Recovered",
        "Vault Unlock",
    ]),
    "pocketglass-beginner-sharedprefs": ("beginner", [
        "Backend Recon", "Session Whoami via Backup", "Account Lookup",
        "Statements via Session Token", "Support Notes Hint", "Exported Provider Dump",
        "Refresh Token Redeemed", "Elevated Accounts List", "Elevated Export",
        "Admin Confirm",
    ]),
    "pocketglass-intermediate-idorapi": ("intermediate", [
        "Backend Recon", "Customer Token Issued", "Own Invoice (IDOR Baseline)",
        "Second Customer's Invoice (IDOR)", "Vendor Payout Invoice (IDOR)",
        "Forged Vendor Role", "Vendor Payout Summary", "Forged Admin Role",
        "Admin Invoice List", "Admin Payout Export",
    ]),
    "pocketglass-veteran-deeplink": ("veteran", [
        "Backend Recon", "Bridge Local File Read", "Shared Prefs Traversal Leak",
        "Session Token Account Lookup", "Support Notes Traversal Leak",
        "Escalation Note via Session", "Admin Command: Dump Tickets",
        "Ticket Summary via Session", "Admin Command: Export Vault",
        "Vault Export Confirmed",
    ]),
    "pocketglass-master-pinbreak": ("master", [
        "Backend Recon", "Pinned Certificate Hash", "Base Checkout Price",
        "Promo Code Applied", "Trusted Client Discount Abuse", "Staging Host Override",
        "Staging Debug Config", "Staging Error Log Leaks Signing Key",
        "Forged Receipt Token", "Checkout Finalized",
    ]),
    "pocketglass-expert-nativelib": ("expert", [
        "Backend Recon", "Native Symbols Exported", "License Check (Wrong Key)",
        "License Check (Recovered Key)", "Pro Unlock Confirmed", "Pro Features via Header",
        "Vault Token Derivation Hint", "Vault Status via Derived Token",
        "Vault Contents via Derived Token", "Vault Export",
    ]),
    "pocketglass-legendary-walletflow": ("legendary", [
        "Backend Recon", "Client-Only Integrity Gate", "Restore Purchases Bypass",
        "Purchase Receipt Issued", "First Receipt Replay", "Credit Threshold Reached",
        "Whale Tier Unlocked", "Staff Promo Redeemed", "Admin Preview Access",
        "Vault Export",
    ]),
    "pocketglass-god-rootchain": ("god", [
        "Backend Recon", "Deep-Link Bridge Config Leak", "Reporting Service Key Recovered",
        "Reporting Service Authenticated", "SSRF Outbound Fetch Confirmed",
        "SSRF Reaches Internal Health", "Direct-Call Segmentation Confirmed",
        "SSRF Reaches Internal Admin Ping", "SSRF Reaches Internal Admin Users",
        "Full Admin Account Takeover",
    ]),
}


def main():
    models.init_db()
    db = models.get_session()
    try:
        seed_game(db, "Pocketglass", POCKETGLASS_BOXES)
    finally:
        db.close()


if __name__ == "__main__":
    main()
