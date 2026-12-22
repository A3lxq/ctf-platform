#!/usr/bin/env python3
"""Creates the Game + Challenge rows for "Crateline" and "Farwatch" --
two brand-new 8-tier games (see NEXT-7-GAMES-PLAN.md). Both games'
all 8 boxes are now built, tested (Crateline via genuine exploitation;
Farwatch via genuine log analysis -- no live exploitation anywhere,
by design, since it's the platform's one defensive/Blue-Team game),
pushed, and wired, as of 2026-12-22 -- both dicts below are complete.

Same idempotent pattern as seed_new_games.py / seed_new_games2.py.
Both games are created in DRAFT status -- starting them (making them
live for players) is a separate, explicit admin action, only to be
taken once every box in a game has passed its own live-exploitation
verification sweep.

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
    "crateline-beginner-lockbypass": ("beginner", [
        "Dashboard Recon", "Lockfile Hash Gap", "Installer Source Leak",
        "Artifact Substitution", "Deploy Credential Leak", "SSH Foothold",
        "Sudo tar Hint", "Build Audit Log", "Root Decommission Note", "Root Compromise",
    ]),
    "crateline-intermediate-typosquat": ("intermediate", [
        "Dashboard Recon", "Resolved Dependency Tree", "Typosquat Identified",
        "Install-Hook RCE Proof", "Deploy Credential Leak", "SSH Foothold",
        "Sudo find Hint", "CI Audit Log", "Root Decommission Note", "Root Compromise",
    ]),
    "crateline-veteran-pipelineinject": ("veteran", [
        "Dashboard Recon", "Substitution Gap Disclosed", "Injection RCE Proof",
        "Signing Key / Secondary Leak", "Deploy Credential Leak", "SSH Foothold",
        "Sudo awk Hint", "CI Audit Log", "Root Decommission Note", "Root Compromise",
    ]),
    "crateline-master-sbomgap": ("master", [
        "Dashboard Recon", "VEX Suppression Disclosed", "Unsafe-Loader Differential Proof",
        "YAML Deserialization RCE", "Deploy Credential Leak", "SSH Foothold",
        "Sudo perl Hint", "Invoice Audit Log", "Root Decommission Note", "Root Compromise",
    ]),
    "crateline-expert-cachepoison": ("expert", [
        "Dashboard Recon", "Cache Key Gap Disclosed", "Cache Entry Poisoned",
        "Victim Build RCE Proof", "Deploy Credential Leak", "SSH Foothold",
        "Sudo gdb Hint", "Cache Audit Log", "Root Decommission Note", "Root Compromise",
    ]),
    "crateline-legendary-signforge": ("legendary", [
        "Dashboard Recon", "Dead-Code Verifier Leak", "Forged Signature Accepted",
        "Deploy RCE Proof", "Deploy Credential Leak", "SSH Foothold",
        "Sudo env Hint", "Deploy Audit Log", "Root Decommission Note", "Root Compromise",
    ]),
    "crateline-god-fullpipeline": ("god", [
        "Dashboard Recon", "Registry Config Leak", "Dependency-Confusion RCE Proof",
        "Stolen Signing Key", "Deploy Credential Leak", "SSH Foothold",
        "Full-Chain Hint", "Forged-Signature Deploy RCE", "CI Audit Log", "Root Compromise",
    ]),
}

FARWATCH_BOXES = {
    "farwatch-noob-scanalert": ("noob", [
        "Log Line Count", "Heaviest Source IP", "Heaviest IP's Port Count",
        "Widest-Scanning IP", "Scanner's Port Count", "Scanner's First Contact",
        "Scanner's Last Contact", "Scanner's One Allowed Port",
        "Benign Heavy Client Confirmed", "Attacker Identification",
    ]),
    "farwatch-beginner-sqlialert": ("beginner", [
        "Log Line Count", "SQLi-Shaped Request Count", "Blocked SQLi Count",
        "Successful Breach Identified", "Breach Source IP", "Breach Payload",
        "Breach Target Path", "Breach HTTP Method", "Noisy Decoy Confirmed",
        "Breach Identification",
    ]),
    "farwatch-intermediate-sprayalert": ("intermediate", [
        "Log Line Count", "Distinct Username Count", "Total Failed Logins",
        "Top Failing Source IP", "Spray's Username Count", "Spray's Password Count",
        "Spray's First Contact", "Compromised Username", "Typo Decoy Confirmed",
        "Compromised Account",
    ]),
    "farwatch-veteran-tunnelwatch": ("veteran", [
        "Log Line Count", "Distinct Apex Domain Count", "Busiest Apex Domain",
        "Tunnel Domain Identified", "Tunnel Source IP", "Tunnel Label Count",
        "Tunnel Label Length", "Decoded Tunnel Payload", "Busy-Domain Confirmation",
        "Tunnel Identification",
    ]),
    "farwatch-master-ruletune": ("master", [
        "Ephemeral Port Rule", "SQLi Payload Rule", "Scanner User-Agent Rule",
        "Off-Hours Admin Rule", "Long Base64 Param Rule", "Specific /24 Range Rule",
        "SSH Attempt Threshold Rule", "Executable Extension Rule",
        "AND-Combination Rule", "OR-Combination Rule",
    ]),
    "farwatch-expert-lateralwatch": ("expert", [
        "Connection Record Count", "Foothold Host Identified", "External Source IP",
        "Foothold Entry Port", "Pivot Host Identified", "Pivot Hop Port",
        "Final Host Identified", "Final Hop Port", "Chain Host Count",
        "Full Lateral Chain",
    ]),
    "farwatch-legendary-alertqueue": ("legendary", [
        "Alert Batch 1", "Alert Batch 2", "Alert Batch 3", "Alert Batch 4",
        "Alert Batch 5", "Alert Batch 6", "Alert Batch 7", "Alert Batch 8",
        "Alert Batch 9", "Alert Batch 10",
    ]),
    "farwatch-god-fullincident": ("god", [
        "Recon Stage: Attacker IP", "Credential Access: Compromised Account",
        "Lateral Movement: Pivot Chain", "Exfiltration: Decoded Payload",
        "Correlation: Spray/Scan IP Match", "Full Timeline Reconstruction",
        "Earliest-Stage Detection Rule", "Correlation: Exfil/Pivot Host Match",
        "Decoy Rejection", "Full Incident Finding",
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
