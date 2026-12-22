#!/usr/bin/env python3
"""Creates the Game + Challenge rows for "Ledgerfall" -- a brand-new
8-tier blockchain/smart-contract security game (see
NEXT-7-GAMES-PLAN.md). Each box runs its own local Anvil (Foundry)
devnet and deploys a fresh vulnerable contract per instance; flags 3-5
are gated on live on-chain state (read via web3.py/eth_call against
that box's own Anvil RPC), never a file. All 8 boxes are built,
live-tested via genuine exploitation (real exploit scripts run against
a live Anvil instance, flags cross-checked against the HMAC formula),
and verified end to end as of 2026-12-21 -- LEDGERFALL_BOXES below is
the complete game.

Same idempotent pattern as seed_new_games.py / seed_new_games2.py /
seed_new_games3.py. Created in DRAFT status -- starting it (making it
live for players) is a separate, explicit admin action.

Run from anywhere: python3 scripts/seed_ledgerfall.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from _game_seed_lib import seed_game  # noqa: E402
from app import models  # noqa: E402

LEDGERFALL_BOXES = {
    "ledgerfall-noob-txorigin": ("noob", [
        "Chain Recon", "Contract Source Leak", "First Player Transaction",
        "Custody Reassigned", "Custody Takeover Confirmed", "SSH Foothold",
        "Sudo find Hint", "Ops Audit Log", "Root Audit Note", "Root Compromise",
    ]),
    "ledgerfall-beginner-overflow": ("beginner", [
        "Chain Recon", "Contract Source Leak", "Loyalty Deposit Confirmed",
        "Unchecked-Arithmetic Wraparound", "Vault Drained", "SSH Foothold",
        "Sudo less Hint", "Ops Audit Log", "Root Audit Note", "Root Compromise",
    ]),
    "ledgerfall-intermediate-reentrancy": ("intermediate", [
        "Chain Recon", "Contract Source Leak", "Vault Deposit Confirmed",
        "Partial Reentrant Drain", "Vault Fully Drained", "SSH Foothold",
        "Sudo vim Hint", "Ops Audit Log", "Root Audit Note", "Root Compromise",
    ]),
    "ledgerfall-veteran-delegateslot": ("veteran", [
        "Chain Recon", "Contract Source Leak", "Rate Library Slot Hijacked",
        "Owner Slot Overwritten", "Proxy Ownership Confirmed", "SSH Foothold",
        "Sudo python3 Hint", "Ops Audit Log", "Root Audit Note", "Root Compromise",
    ]),
    "ledgerfall-master-accesscontrol": ("master", [
        "Chain Recon", "Contract Source Leak", "Re-Initialization Accepted",
        "Owner Overwritten", "Vault Ownership Confirmed", "SSH Foothold",
        "Sudo cp Hint", "Ops Audit Log", "Root Audit Note", "Root Compromise",
    ]),
    "ledgerfall-expert-oraclemanip": ("expert", [
        "Chain Recon", "Contract Source Leak", "AMM Price Spiked",
        "Inflated-Collateral Borrow", "Lending Vault Drained", "SSH Foothold",
        "Sudo tar Hint", "Ops Audit Log", "Root Audit Note", "Root Compromise",
    ]),
    "ledgerfall-legendary-sigreplay": ("legendary", [
        "Chain Recon", "Contract Source Leak", "Signature Replayed",
        "Payer Balance Drained", "Points Bank Drained", "SSH Foothold",
        "Sudo awk Hint", "Ops Audit Log", "Root Audit Note", "Root Compromise",
    ]),
    "ledgerfall-god-vaultdrain": ("god", [
        "Chain Recon", "Contract Source Leak", "Oracle Price Spiked",
        "Reward Balance Decreased", "GodVault Fully Drained", "SSH Foothold",
        "Sudo nano Hint", "Ops Audit Log", "Root Audit Note", "Root Compromise",
    ]),
}

if __name__ == "__main__":
    db = models.SessionLocal()
    try:
        seed_game(db, "Ledgerfall", LEDGERFALL_BOXES)
        db.commit()
    finally:
        db.close()
