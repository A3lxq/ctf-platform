#!/usr/bin/env python3
"""Creates the Game + Challenge rows for "Palimpsest Retail",
"Fathomline", and "Ironveil Systems" (the three new 8-tier games, 24
boxes total -- see ctf-orchestrator's own boxes-src/ and
orchestrator/boxes/specs/ for the actual box content) in this
platform's own database.

Same pattern as seed_new_games.py (Domain Zero Directory / Cloudbreak
Pipeline): idempotent, re-running this skips any game that already
exists by name, and skips any (box_id, flag_number) that already has
a Challenge row in that game -- safe to run again after a partial
run. All three games are created in DRAFT status, never started
automatically; starting a game (making it live for players) is a
separate, explicit admin action (POST /api/admin/games/{id}/start).

Run from anywhere: python3 scripts/seed_new_games2.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from _game_seed_lib import seed_game  # noqa: E402
from app import models  # noqa: E402

# box_id -> (tier, [10 titles, flags 1..10])
PALIMPSEST_BOXES = {
    "palimpsest-noob-mvp": ("noob", [
        "Storefront Recon", "Backup Script Leak", "Deploy Notes Leak",
        "Order IDOR", "Account IDOR", "SSH Foothold", "GTFOBins Hint",
        "GTFOBins Root Log", "Post-Escalation Checkpoint", "Root Compromise",
    ]),
    "palimpsest-beginner-relaunch": ("beginner", [
        "Release Checklist Leak", "Review IDOR", "Login SQLi Bypass",
        "Ops Lead Credential Leak", "Invoice Path Traversal", "SSH Credential Leak",
        "SSH User Shell", "GTFOBins Root Log", "Post-Escalation Checkpoint",
        "Root Compromise",
    ]),
    "palimpsest-intermediate-storefrontrefresh": ("intermediate", [
        "Undocumented Refresher Leak", "IDOR Credential Leak", "Invoice Archive Traversal",
        "Stored XSS Admin Secret", "Account Settings CSRF", "Approval Page CSRF",
        "SSH User Shell", "GTFOBins Root Log", "Post-Escalation Checkpoint",
        "Root Compromise",
    ]),
    "palimpsest-master-marketplacepivot": ("master", [
        "Archived Draft Note Leak", "Listing Search SQLi", "Stored XSS Admin Secret",
        "Malicious File Upload", "CORS Misconfiguration", "Checkout Catalog Bug",
        "SSH User Shell", "GTFOBins Root Log", "Post-Escalation Checkpoint",
        "Root Compromise",
    ]),
    "palimpsest-expert-integrationspush": ("expert", [
        "Integrations Changelog Leak", "Integrations Export SQLi", "Stored XSS Admin Secret",
        "Internal Control-Plane SSRF", "Supplier Catalog XXE", "OS Command Injection",
        "SSH User Shell", "GTFOBins Root Log", "Post-Escalation Checkpoint",
        "Root Compromise",
    ]),
    # Veteran tier: a real nginx CL.TE request-smuggling desync (flag 5),
    # redesigned around nginx's own keepalive pooling since the classic
    # response-queue-poisoning win condition doesn't apply to it.
    "palimpsest-veteran-identityoverhaul": ("veteran", [
        "Migration Note Leak", "Export SQLi", "JWT alg:none Forgery",
        "OAuth + Host Header Bypass", "HTTP Request Smuggling", "Loyalty Coupon Race Condition",
        "SSH User Shell", "GTFOBins Root Log", "Post-Escalation Checkpoint",
        "Root Compromise",
    ]),
    "palimpsest-legendary-platformrewrite": ("legendary", [
        "Changelog Leak / Insecure Deserialization", "Export SQLi / Upload Traversal",
        "Stored XSS / Command Injection", "Cart Restore Deserialization",
        "Server-Side Template Injection", "Python-Native Prototype Pollution",
        "SSH User Shell", "GTFOBins Root Log", "Post-Escalation Checkpoint",
        "Root Compromise",
    ]),
    # God capstone: folds all 21 prior bug categories across the three new
    # games into flags 1-2 (multiple independent alt routes to each), plus
    # GraphQL/NoSQL injection, cache poisoning/deception, an exposed OpenAPI
    # doc, and prompt injection against a self-contained rule-based assistant.
    "palimpsest-god-production": ("god", [
        "Cutover Note Leak (Multi-Route)", "Export SQLi (Multi-Route)",
        "GraphQL + NoSQL Injection", "Cache Poisoning + Deception",
        "Exposed OpenAPI Document", "Prompt Injection vs. Rule-Based Assistant",
        "SSH User Shell", "GTFOBins Root Log", "Post-Escalation Checkpoint",
        "Root Compromise",
    ]),
}

FATHOMLINE_BOXES = {
    "fathomline-noob-chartserver": ("noob", [
        "FTP Banner Recon", "Vessel Roster Leak", "Archive Readme Leak",
        "Backup Config Leak", "Restricted Share Access", "SSH Foothold",
        "GTFOBins Hint", "GTFOBins Root Log", "Post-Escalation Checkpoint",
        "Root Compromise",
    ]),
    "fathomline-beginner-switchyard": ("beginner", [
        "SNMP sysDescr Leak", "SNMP sysContact Leak", "SNMP sysLocation Leak",
        "Switch Inventory Leak", "NetOps Credential Leak", "SSH Foothold",
        "GTFOBins Hint", "GTFOBins Root Log", "Post-Escalation Checkpoint",
        "Root Compromise",
    ]),
    "fathomline-intermediate-crewshare": ("intermediate", [
        "Crew Share Welcome Leak", "Crew Roster Leak", "Ops Share Readme Leak",
        "Maintenance Backup Leak", "SSH Foothold", "GTFOBins Hint",
        "Privesc Checkpoint", "NFS no_root_squash Privesc", "Post-Escalation Checkpoint",
        "Root Compromise",
    ]),
    # Master tier: real bind9 + Samba. An LLMNR/NBT-NS forced-auth
    # coercion (a "File-Check Validator" service) relayed into an
    # NTLM-relay RCE via ntlmrelayx.
    "fathomline-master-shorerelay": ("master", [
        "DNS Zone Recon", "DNS Zone Secondary Record", "DNS Zone Tertiary Record",
        "Dropbox Share Leak", "NTLM Relay Capture", "Private Share Engineering Notes",
        "SSH Foothold", "GTFOBins Hint", "GTFOBins Root Log (tar)",
        "Root Compromise",
    ]),
    # Expert tier: unauthenticated Redis RCE via CONFIG SET dir/dbfilename
    # + SAVE (re-enabled enable-protected-configs), writing an SSH key.
    "fathomline-expert-telemetrycache": ("expert", [
        "Redis Service Banner", "Redis Persistence Hint", "Redis CONFIG Exposure",
        "SSH Key Injection RCE", "SSH Key Injection Foothold", "SSH Foothold Confirmed",
        "SSH User Shell", "GTFOBins Hint", "GTFOBins Root Log (gawk)",
        "Root Compromise",
    ]),
    # Legendary tier: real Asterisk chan_sip + no-ACL mosquitto MQTT,
    # genuine DTMF-over-RTP (RFC4733/2833) decode.
    "fathomline-legendary-shiptoshore": ("legendary", [
        "SIP UserAgent Banner", "SIP Realm Leak", "SIP Credential Crack",
        "Scheduled Call CallerID Leak", "DTMF-over-RTP Capture", "MQTT Telemetry Leak",
        "MQTT Command Ack", "SSH User Shell", "Post-Escalation Checkpoint",
        "Root Compromise",
    ]),
    # Veteran tier: pure pcap forensics, no live target -- a real
    # Scapy-generated deterministic capture, 10 distinct tshark-based
    # extraction/reassembly techniques.
    "fathomline-veteran-incidentcapture": ("veteran", [
        "FTP Banner Hex Decode", "Handoff Notes Extraction", "SMB PDU Reassembly",
        "Mirrored Port Payload", "Patchnote Base64 Decode", "Byte-Split Hex Reassembly",
        "Keystream-Sealed Flag", "Asset Inventory Key", "Final Hex Decode",
        "Full Chain Reconstruction",
    ]),
    # God capstone of Fathomline: real unauthenticated Modbus TCP
    # FC01/03/04/05/06/0x11 exploitation plus HMI command injection.
    "fathomline-god-engineroom": ("god", [
        "PLC Asset Tag Read", "Modbus Coil Bit Decode", "Modbus Maintenance Log",
        "Overspeed Trip Injection", "Unsafe Fuel/RPM Injection", "RTU Device ID Leak",
        "Maintenance Ticket Hint", "HMI Command Injection Shell", "Post-Escalation Checkpoint",
        "Root Compromise",
    ]),
}

# Every Ironveil box is a compiled daemon speaking its own custom binary
# protocol: flags 1,3,4,5 are the live crypto/protocol attack chain, flag
# 2 is a leftover field-test placeholder findable via `strings` on the
# binary (a deliberate alternate/easier route baked in at build time,
# same multi-route-to-one-flag convention Palimpsest's later tiers use),
# and flags 6-10 are the standard SSH-foothold+GTFOBins-privesc tail.
IRONVEIL_BOXES = {
    # Noob: single-byte repeating XOR "encryption".
    "ironveil-noob-fieldlink": ("noob", [
        "XOR Key Recovery", "Binary Strings Leak", "Frame Decryption",
        "Ciphertext Forgery", "Command Injection via Weak Cipher", "SSH Foothold",
        "GTFOBins Hint", "GTFOBins Root Shell", "Post-Escalation Checkpoint",
        "Root Compromise",
    ]),
    # Beginner: AES-128-ECB session tokens, no MAC/chaining -- splice an
    # "admin"-padded ciphertext block into your own token's role slot.
    "ironveil-beginner-vaulttoken": ("beginner", [
        "Token Structure Recon", "Binary Strings Leak", "ECB Block Splice",
        "Forged Admin Token", "Admin Command Confirmed", "SSH Foothold",
        "GTFOBins Hint", "GTFOBins Root Shell", "Post-Escalation Checkpoint",
        "Root Compromise",
    ]),
    # Intermediate: admin bootstrap secret is glibc rand() seeded from
    # wall-clock time -- reconstruct the seed window from reported uptime.
    "ironveil-intermediate-keycycle": ("intermediate", [
        "Uptime Recon", "Binary Strings Leak", "PRNG Bootstrap Brute Force",
        "Admin Bootstrap Secret Recovered", "Admin Command Confirmed", "SSH Foothold",
        "GTFOBins Hint", "GTFOBins Root Shell", "Post-Escalation Checkpoint",
        "Root Compromise",
    ]),
    # Master: AES-128-CTR with a fixed key AND fixed nonce -- a two-time
    # pad. XOR two ciphertexts under the same keystream to cancel it out.
    "ironveil-master-beacon": ("master", [
        "RELAY/FETCH Recon", "Binary Strings Leak", "Two-Time Pad Keystream Recovery",
        "Message Decryption", "Fixed-Key Confirmation (DIAG)", "SSH Foothold",
        "GTFOBins Hint", "GTFOBins Root Shell", "Post-Escalation Checkpoint",
        "Root Compromise",
    ]),
    # Expert: a real CBC padding oracle via the UNWRAP diagnostic command.
    "ironveil-expert-securemail": ("expert", [
        "SAMPLE Envelope Recon", "Binary Strings Leak", "Single-Block Padding Oracle",
        "INBOX Multi-Block Decryption", "Operator Credential Recovered", "SSH Foothold",
        "GTFOBins Hint", "GTFOBins Root Shell", "Post-Escalation Checkpoint",
        "Root Compromise",
    ]),
    # Veteran: a real timing-attack HMAC-compare forgery (non-constant-
    # time byte-by-byte signature check).
    "ironveil-veteran-sentinel": ("veteran", [
        "Signature Scheme Recon", "Binary Strings Leak", "Timing Side-Channel Discovery",
        "Byte-by-Byte Timing Attack", "Forged Signature Accepted", "SSH Foothold",
        "GTFOBins Hint", "GTFOBins Root Shell", "Post-Escalation Checkpoint",
        "Root Compromise",
    ]),
    # Legendary: genuine Hastad broadcast RSA (e=3, no padding, 3+
    # recipients) -- CRT combination + integer cube root.
    "ironveil-legendary-broadcast": ("legendary", [
        "Firmware Broadcast Recon", "Binary Strings Leak", "CRT Combination",
        "Integer Cube Root Extraction", "Plaintext Command Recovered", "SSH Foothold",
        "GTFOBins Hint", "GTFOBins Root Shell", "Post-Escalation Checkpoint",
        "Root Compromise",
    ]),
    # God capstone of Ironveil Systems: a real SHA-256 length-extension
    # attack (secret || message signing) chained into a genuine ret2win
    # stack buffer overflow RCE.
    "ironveil-god-core": ("god", [
        "Signature Scheme Recon", "Binary Strings Leak", "Length-Extension Forgery",
        "Extended Command Accepted", "Buffer Overflow Discovery", "Return Address Leak",
        "Ret2Win RCE", "SSH User Shell", "Post-Escalation Checkpoint",
        "Root Compromise",
    ]),
}


def main():
    models.init_db()
    db = models.get_session()
    try:
        seed_game(db, "Palimpsest Retail", PALIMPSEST_BOXES)
        seed_game(db, "Fathomline", FATHOMLINE_BOXES)
        seed_game(db, "Ironveil Systems", IRONVEIL_BOXES)
    finally:
        db.close()


if __name__ == "__main__":
    main()
