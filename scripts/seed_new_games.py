#!/usr/bin/env python3
"""Creates the Game + Challenge rows for "Domain Zero Directory" and
"Cloudbreak Pipeline" (the two new 8-tier games, 16 boxes total --
see ctf-orchestrator's own boxes-src/ and orchestrator/boxes/specs/
for the actual box content) in this platform's own database.

Idempotent: re-running this skips any game that already exists by
name, and skips any (box_id, flag_number) that already has a
Challenge row in that game -- safe to run again after a partial run.
Both games are created in DRAFT status, never started automatically;
starting a game (making it live for players) is a separate, explicit
admin action (POST /api/admin/games/{id}/start), same as every other
game.

Run from anywhere: python3 scripts/seed_new_games.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from _game_seed_lib import seed_game  # noqa: E402
from app import models  # noqa: E402

# box_id -> (tier, [10 titles, flags 1..10])
DOMAINZERO_BOXES = {
    "domainzero-noob-reception": ("noob", [
        "Reception Share Recon", "Staff Directory Leak", "Ops Archive Access",
        "Backup Config Leak", "Secure Ops Memo", "SSH Foothold", "Privesc Hint",
        "GTFOBins Escalation", "Post-Escalation Note", "Root Compromise",
    ]),
    "domainzero-beginner-helpdesk": ("beginner", [
        "Helpdesk Recon", "Ticket Submission", "Prototype Pollution Merge",
        "Pollution Confirmed", "Admin Flag Leak", "Full Admin Bypass",
        "SSH User Shell", "Privesc Hint", "Escalation Checkpoint", "Root Compromise",
    ]),
    "domainzero-intermediate-domainedge": ("intermediate", [
        "Reception Share Recon", "Employee List Leak", "IT Policy Hint",
        "Weak Password Confirmed", "HR Confidential Access", "Escalation Note",
        "IT Admin Drop", "Handoff Notes", "Escalation Account Description",
        "Administrator Description",
    ]),
    "domainzero-veteran-breachlog": ("veteran", [
        "SIEM Export Recon", "Case Index Leak", "Incident Log Credential",
        "Analyst Account Confirmed", "Kerberoastable Account Found", "IR Case Files",
        "IR Handoff Notes", "Privileged Ops Access", "Privileged Ops Notes",
        "krbtgt Description (AD Finale)",
    ]),
    "domainzero-master-twosites": ("master", [
        "Reception Share Recon", "Ops Archive Readme", "Backoffice Password Dump",
        "Second Site Pivot", "Internal API Recon", "Second Credential Found",
        "SSH User Shell", "Privesc Hint", "Escalation Checkpoint", "Root Compromise",
    ]),
    "domainzero-expert-directory": ("expert", [
        "Staff Notices Recon", "App Rollout Hint", "Directory Foothold",
        "Credential Confirmed", "svc-reports Description", "Reports Archive Access",
        "Quarterly Notes", "IT Vault Handoff", "IT Vault Closing Note",
        "Domain Admins ACL Finale",
    ]),
    "domainzero-legendary-domainfall": ("legendary", [
        "Corp Share Recon", "Staff Directory Leak", "Migration Account Description",
        "Domain Admins ACL Hint", "Boardroom Restricted Access", "Self-Escalation Confirmed",
        "Takeover Confirmed", "Decommission Notes", "Cleanup Todo", "Domain Root Flag",
    ]),
    "domainzero-god-pipeline": ("god", [
        "CI Dashboard Recon", "Pipeline Docs", "Onboarding Share Leak",
        "ci-viewer LDAPS Bind", "Nightly Build Job", "Argument Injection RCE",
        "Container Escape Confirmed", "Escape Next Steps", "Decommission Notes",
        "Pipeline Root Flag",
    ]),
}

CLOUDBREAK_BOXES = {
    "cloudbreak-noob-bucket": ("noob", [
        "Public Assets Recon", "Bucket README", "Deploy Log Leak",
        "Backups Bucket Access", "App Config Leak", "Private Memo",
        "Employee Portal Creds", "SSH User Shell", "GTFOBins Escalation", "Root Compromise",
    ]),
    "cloudbreak-beginner-gitleak": ("beginner", [
        "Site Recon", "Status Page", "Robots.txt Hint", "Git History Secret",
        "Hidden Admin Panel", "SSH User Shell", "Privesc Hint", "GTFOBins Escalation",
        "Post-Escalation Checkpoint", "Root Compromise",
    ]),
    "cloudbreak-intermediate-metadata": ("intermediate", [
        "App Docs Recon", "Changelog Hint", "SSRF Internal Ping", "IMDS Role Name",
        "Stolen Temp Credentials", "Secrets Manager Value", "SSH User Shell",
        "Privesc Hint", "GTFOBins Escalation", "Root Compromise",
    ]),
    "cloudbreak-veteran-layers": ("veteran", [
        "App Docs Recon", "Changelog Hint", "Artifact Layer Recon",
        "Layer Archaeology", "Removed Secret Recovered", "Deploy Credential Found",
        "SSH User Shell", "GTFOBins Escalation", "Post-Escalation Checkpoint",
        "Root Compromise",
    ]),
    "cloudbreak-master-frontdoor": ("master", [
        "Front Proxy Recon", "Front Proxy Docs", "Request Smuggling Foothold",
        "Admin Dashboard Access", "Internal Admin API Flag", "SSH User Shell",
        "Privesc Hint", "GTFOBins Escalation", "Post-Escalation Checkpoint",
        "Root Compromise",
    ]),
    "cloudbreak-expert-k8sedge": ("expert", [
        "App Recon", "App Docs", "Deserialization Error Leak", "RCE Proof-of-Concept",
        "ServiceAccount Token Hint", "Stolen K8s Secret", "Hidden Admin Console",
        "Admin Ops Panel", "Decommission Notes", "Compromise Complete",
    ]),
    "cloudbreak-legendary-fullstack": ("legendary", [
        "Platform Docs", "Changelog Hint", "Legacy Site .git Exposure",
        "Git History Access Key", "SSRF Reaches Vault", "Vault Secret Retrieved",
        "SSH User Shell", "GTFOBins Escalation", "Decommission Notes", "Root Compromise",
    ]),
    "cloudbreak-god-clusterbreak": ("god", [
        "Cluster Tools Recon", "Config Preview Docs", "PyYAML Version Hint",
        "Unsafe Loader Leak", "YAML Deserialization RCE", "ServiceAccount Recon Secret",
        "RBAC Self-Escalation", "Cluster-Admin Vault 1", "Cluster-Admin Vault 2",
        "Cluster-Admin Vault 3",
    ]),
}


def main():
    models.init_db()
    db = models.get_session()
    try:
        seed_game(db, "Domain Zero Directory", DOMAINZERO_BOXES)
        seed_game(db, "Cloudbreak Pipeline", CLOUDBREAK_BOXES)
    finally:
        db.close()


if __name__ == "__main__":
    main()
