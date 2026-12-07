"""Static catalog of the box_ids ctf-orchestrator knows how to host --
mirrors orchestrator/boxes/registry.py + specs/*.yaml. Hardcoded here for
Phase A; once the orchestrator's Phase-B GET /boxes patch lands, this
becomes a fallback/cache rather than the only source, but validation
logic should keep working identically either way.

"front_door_ports" lists every port players connect to directly (not
just the one entry_port the orchestrator's /instances response returns
today) -- used for display ("ssh"/"http" badges) until the orchestrator's
own ports-field patch (Phase B) makes this redundant with live data.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class BoxCatalogEntry:
    box_id: str
    display_name: str
    tier: str  # for grouping in the UI: noob -> legendary
    front_door_ports: tuple[tuple[int, str], ...]  # (port, protocol_label)
    max_flag_number: int


BOXES: dict[str, BoxCatalogEntry] = {
    "noob-orientation-server": BoxCatalogEntry(
        "noob-orientation-server", "Orientation Server", "noob",
        ((80, "http"), (21, "ftp"), (22, "ssh")), 10,
    ),
    "beginner-reading-room": BoxCatalogEntry(
        "beginner-reading-room", "Reading Room", "beginner",
        ((80, "http"),), 10,
    ),
    "intermediate-portside": BoxCatalogEntry(
        "intermediate-portside", "Portside", "intermediate",
        ((5000, "http"),), 10,
    ),
    "veteran-aftermath": BoxCatalogEntry(
        "veteran-aftermath", "Aftermath", "veteran",
        ((80, "http"), (22, "ssh")), 10,
    ),
    "master-two-offices": BoxCatalogEntry(
        "master-two-offices", "Two Offices", "master",
        ((5000, "http"), (22, "ssh")), 10,
    ),
    "expert-the-annex": BoxCatalogEntry(
        "expert-the-annex", "The Annex", "expert",
        ((5000, "http"),), 10,
    ),
    "god-the-ferryman": BoxCatalogEntry(
        "god-the-ferryman", "The Ferryman", "god",
        ((5000, "http"),), 10,
    ),
    "legendary-ferrymans-relay": BoxCatalogEntry(
        "legendary-ferrymans-relay", "Ferryman's Relay", "legendary",
        ((5000, "http"), (22, "ssh")), 10,
    ),
    # A crossover from a different fictional universe (Synnefo Academy,
    # not Halcyon Protocol) -- doesn't try to occupy a rung on the
    # 8-tier ladder above, hence its own "bonus" tier. Only 5 scoring
    # flags, not 10 -- it genuinely has 5 decoys alongside them, never
    # derived/scored, same category as every other box's own static
    # decoy files (Noob already ships a flag_fake.txt).
    "bonus-forgotten-administrator": BoxCatalogEntry(
        "bonus-forgotten-administrator", "The Forgotten Administrator", "bonus",
        ((5000, "http"), (22, "ssh")), 5,
    ),
    # A second crossover, from yet another standalone universe/scenario
    # (a corporate "Apex Cyber Defense" pentesting exam) -- rated
    # Beginner-equivalent, but still filed under "bonus" rather than
    # colliding with the existing "beginner" rung already occupied by
    # beginner-reading-room. 4 scoring flags: web recon, SSH user shell,
    # a third flag also surfaced over FTP (on the source OVA this
    # duplicated the root flag verbatim -- rebuilt here as a genuinely
    # distinct 4th-flag box instead), and root compromise.
    "bonus-apex-cyber-defense": BoxCatalogEntry(
        "bonus-apex-cyber-defense", "Apex Cyber Defense", "bonus",
        ((80, "http"), (21, "ftp"), (2222, "ssh")), 4,
    ),
    # First box of "Domain Zero Directory" -- a new 8-tier game (separate
    # from the Halcyon Protocol ladder above), a classic on-prem
    # corporate red-team engagement against the fictional "Meridian
    # Systems". Noob tier: SMB share enumeration, a leaked config-backup
    # credential, SSH foothold via password reuse, sudo/GTFOBins ('less')
    # privesc. 10 real flags, matching the Halcyon boxes' own convention.
    "domainzero-noob-reception": BoxCatalogEntry(
        "domainzero-noob-reception", "Reception", "noob",
        ((22, "ssh"), (445, "smb"), (139, "smb")), 10,
    ),
    # First box of "Cloudbreak Pipeline" -- the second new 8-tier game, a
    # cloud-native/DevOps-flavored engagement against the fictional
    # "Nimbus Freight" logistics startup. Noob tier: object-storage
    # bucket enumeration, a leaked cloud storage credential, SSH foothold
    # via password reuse, sudo/GTFOBins ('tar') privesc. Deliberately
    # distinct mechanics from domainzero-noob-reception above despite
    # being the same tier in a sibling game.
    "cloudbreak-noob-bucket": BoxCatalogEntry(
        "cloudbreak-noob-bucket", "Bucket", "noob",
        ((22, "ssh"), (9000, "http")), 10,
    ),
    # Beginner tier of Domain Zero Directory: a real, dependency-free
    # Node.js app with a genuine prototype-pollution auth bypass (naive
    # recursive merge, no __proto__/constructor/prototype key
    # filtering -- the same bug class as several real npm CVEs).
    "domainzero-beginner-helpdesk": BoxCatalogEntry(
        "domainzero-beginner-helpdesk", "Helpdesk", "beginner",
        ((22, "ssh"), (5000, "http")), 10,
    ),
    # Beginner tier of Cloudbreak Pipeline: a real exposed .git
    # directory (genuine `git clone` against it works, including
    # `git update-server-info`) leaking a secret removed from HEAD but
    # still recoverable from history -- the classic real-world
    # "exposed .git directory" bug class.
    "cloudbreak-beginner-gitleak": BoxCatalogEntry(
        "cloudbreak-beginner-gitleak", "Gitleak", "beginner",
        ((22, "ssh"), (80, "http")), 10,
    ),
    # Intermediate tier of Domain Zero Directory: a real Samba AD DC.
    # Password spraying the usernames leaked by Noob's SMB share finds
    # the foothold (AS-REP Roasting was dropped after a spike confirmed
    # Samba's KDC always enforces pre-auth); the authenticated LDAPS
    # bind then reads Administrator's own description attribute (a
    # default AD ACL) for the remaining flags.
    "domainzero-intermediate-domainedge": BoxCatalogEntry(
        "domainzero-intermediate-domainedge", "Domain Edge", "intermediate",
        ((445, "smb"), (139, "smb"), (389, "ldap"), (636, "ldaps"), (88, "kerberos"),
         (464, "kpasswd"), (53, "dns"), (135, "rpc"), (3268, "gc"), (3269, "gc-ssl")), 10,
    ),
    # Intermediate tier of Cloudbreak Pipeline: a real SSRF vulnerability
    # pivoted to a fake cloud instance metadata service (IMDS) to steal
    # temporary credentials, then a fake Secrets Manager to recover an
    # SSH credential. Distinct objective from intermediate-portside's
    # own SSRF (which targets an internal diagnostics API, not cloud
    # credentials).
    "cloudbreak-intermediate-metadata": BoxCatalogEntry(
        "cloudbreak-intermediate-metadata", "Metadata", "intermediate",
        ((5000, "http"), (22, "ssh")), 10,
    ),
    # Veteran tier of Cloudbreak Pipeline: Docker image layer
    # archaeology. A secret added in an early build layer, then
    # "deleted" in a later layer via a real OCI/OverlayFS whiteout
    # marker, is still fully recoverable from the early layer's own
    # tarball directory.
    "cloudbreak-veteran-layers": BoxCatalogEntry(
        "cloudbreak-veteran-layers", "Layers", "veteran",
        ((5000, "http"), (22, "ssh")), 10,
    ),
    # Master tier of Cloudbreak Pipeline: a real HTTP request-smuggling
    # (CL.TE) desync against a hand-rolled front proxy reaches an
    # internal-only admin API. The front proxy also doubles as a
    # published SSH bastion (port 2222) relaying straight through to
    # the internal host, so the box stays completable end-to-end over
    # its own published ports alone.
    "cloudbreak-master-frontdoor": BoxCatalogEntry(
        "cloudbreak-master-frontdoor", "Front Door", "master",
        ((80, "http"), (2222, "ssh")), 10,
    ),
    # Master tier of Domain Zero Directory: Pass-the-Hash lateral
    # pivot (a raw NTLM hash used directly as the credential, no
    # cracking needed) plus GraphQL introspection/overfetch on an
    # internal API. frontdesk (the real Samba AD DC) also relays
    # :2222->backoffice:22 and :4000->backoffice:4000 so the box stays
    # completable end-to-end over its own published ports alone.
    "domainzero-master-twosites": BoxCatalogEntry(
        "domainzero-master-twosites", "Two Sites", "master",
        ((445, "smb"), (139, "smb"), (389, "ldap"), (636, "ldaps"), (88, "kerberos"),
         (464, "kpasswd"), (53, "dns"), (135, "rpc"), (3268, "gc"), (3269, "gc-ssl"),
         (2222, "ssh"), (4000, "graphql")), 10,
    ),
    # Expert tier of Domain Zero Directory: AD ACL abuse
    # (ForceChangePassword) discovered via an authenticated LDAP read,
    # plus a NoSQL operator-injection auth bypass on a supporting
    # internal app. directory also relays :8080->search-intranet:5000
    # so the box stays completable end-to-end over its own published
    # ports alone.
    "domainzero-expert-directory": BoxCatalogEntry(
        "domainzero-expert-directory", "Directory", "expert",
        ((445, "smb"), (139, "smb"), (389, "ldap"), (636, "ldaps"), (88, "kerberos"),
         (464, "kpasswd"), (53, "dns"), (135, "rpc"), (3268, "gc"), (3269, "gc-ssl"),
         (8080, "http")), 10,
    ),
    # Veteran tier of Domain Zero Directory: real Kerberoasting against
    # a real Samba AD DC. A SIEM log export leaks a credential via a
    # DEBUG-level trace line; kinit+kvno extracts a real $krb5tgs$23$
    # hash for a Kerberoastable service account, cracked offline.
    "domainzero-veteran-breachlog": BoxCatalogEntry(
        "domainzero-veteran-breachlog", "Breach Log", "veteran",
        ((445, "smb"), (139, "smb"), (389, "ldap"), (636, "ldaps"), (88, "kerberos"),
         (464, "kpasswd"), (53, "dns"), (135, "rpc"), (3268, "gc"), (3269, "gc-ssl")), 10,
    ),
    # Expert tier of Cloudbreak Pipeline: a real Java insecure
    # deserialization RCE, then stealing the pod's own mounted
    # ServiceAccount token to abuse a real, narrowly-scoped Kubernetes
    # RBAC grant. Kubernetes-only -- the orchestrator rejects a
    # Docker-backend request for this box_id with a clean 400.
    "cloudbreak-expert-k8sedge": BoxCatalogEntry(
        "cloudbreak-expert-k8sedge", "K8s Edge", "expert",
        ((5000, "http"),), 10,
    ),
    # Legendary tier of Domain Zero Directory: real AD ACL abuse
    # (a leftover WriteProperty+Self-Membership grant on Domain
    # Admins) culminating in genuine domain takeover -- a real
    # Administrator password reset, not literal DCSync (confirmed via
    # a pre-build spike not to work reliably against Samba AD).
    "domainzero-legendary-domainfall": BoxCatalogEntry(
        "domainzero-legendary-domainfall", "Domain Fall", "legendary",
        ((445, "smb"), (139, "smb"), (389, "ldap"), (636, "ldaps"), (88, "kerberos"),
         (464, "kpasswd"), (53, "dns"), (135, "rpc"), (3268, "gc"), (3269, "gc-ssl")), 10,
    ),
    # Legendary tier of Cloudbreak Pipeline, the finale: a real exposed
    # .git directory on a decommissioned legacy static site leaks a
    # cloud-style access key, which then unlocks an internal vault
    # service reachable only via the main app's own SSRF-vulnerable
    # /fetch endpoint -- synthesizing this game's own earlier git-leak
    # and SSRF mechanics into one chain, ending in a real `sudo man man`
    # GTFOBins pager-escape root shell.
    "cloudbreak-legendary-fullstack": BoxCatalogEntry(
        "cloudbreak-legendary-fullstack", "Fullstack", "legendary",
        ((80, "http"), (5000, "http"), (22, "ssh")), 10,
    ),
    # God capstone of Cloudbreak Pipeline, the hardest/most novel
    # finale in either new game: a real PyYAML unsafe-loader RCE
    # steals the pod's own ServiceAccount token, then abuses a
    # deliberately over-privileged RBAC grant (create rolebindings +
    # bind clusterroles, nothing else) to self-escalate to
    # cluster-admin -- scoped safely to the instance's own namespace,
    # confirmed empirically to never leak cross-namespace.
    # Kubernetes-only.
    "cloudbreak-god-clusterbreak": BoxCatalogEntry(
        "cloudbreak-god-clusterbreak", "Clusterbreak", "god",
        ((5000, "http"),), 10,
    ),
    # God capstone of Domain Zero Directory, the "ultimate domain
    # compromise becomes infrastructure compromise" finale: a leaked
    # onboarding credential unlocks a CI/CD dashboard whose nightly
    # build job has a real, unsanitized parameter -- RCE on a runner
    # container that has docker.sock mounted into it, escalating to a
    # real container escape. Reuses legendary-ferrymans-relay's own
    # proven nested-dind isolation (this instance's own disposable
    # Docker daemon, never the real host's). Docker backend only.
    "domainzero-god-pipeline": BoxCatalogEntry(
        "domainzero-god-pipeline", "Pipeline", "god",
        ((8080, "http"), (22, "ssh")), 10,
    ),
}

# God is each game's final/hardest capstone, Legendary one step below it
# -- confirmed explicitly by the user, not the order the original 8
# Halcyon boxes happened to be *built* in. Swapped from the original
# ["...", "god", "legendary", ...] (which predates that confirmation) so
# every game's display order is consistent, including Halcyon Protocol's
# own existing legendary-ferrymans-relay/god-the-ferryman pair.
TIER_ORDER = ["noob", "beginner", "intermediate", "veteran", "master", "expert", "legendary", "god", "bonus"]


def is_known_box_id(box_id: str) -> bool:
    return box_id in BOXES


def box_ids_sorted_by_tier() -> list[str]:
    return sorted(BOXES, key=lambda b: TIER_ORDER.index(BOXES[b].tier))


# Fallback for ports a box's own front_door_ports doesn't cover -- an
# admin-uploaded custom box has no BOXES entry at all, and this is also
# a safety net for any gap in a known box's curated list.
WELL_KNOWN_PORT_LABELS: dict[int, str] = {
    20: "ftp-data", 21: "ftp", 22: "ssh", 23: "telnet", 25: "smtp", 53: "dns",
    80: "http", 88: "kerberos", 110: "pop3", 111: "rpc", 135: "rpc", 139: "smb",
    143: "imap", 389: "ldap", 443: "https", 445: "smb", 464: "kpasswd",
    465: "smtps", 587: "smtp", 636: "ldaps", 993: "imaps", 995: "pop3s",
    1433: "mssql", 2222: "ssh", 3268: "gc", 3269: "gc-ssl", 3306: "mysql",
    3389: "rdp", 5432: "postgres", 5900: "vnc", 6379: "redis",
    8080: "http", 8443: "https", 9200: "elasticsearch", 27017: "mongodb",
}


def port_label(box_id: str, port: int) -> str | None:
    """Best-effort service label for one published port (e.g. "ssh",
    "ldap") -- checks the box's own curated front_door_ports first
    (already comprehensive for every existing box, including internal
    AD/Kerberos ports), then a well-known-port table for custom
    admin-uploaded boxes or any gap in the curated list. None if truly
    unknown, so callers can fall back to the raw transport protocol."""
    entry = BOXES.get(box_id)
    if entry is not None:
        for p, label in entry.front_door_ports:
            if p == port:
                return label
    return WELL_KNOWN_PORT_LABELS.get(port)


def label_ports(box_id: str, ports: list | None) -> list | None:
    """Returns a new ports list with a 'label' key added to each entry
    -- shared by TeamInstanceResponse and AdminInstanceResponse so
    player and admin views label ports identically. Never mutates the
    input list/dicts (those may be the same objects backing a
    TeamInstance ORM row)."""
    if not ports:
        return ports
    labeled = []
    for p in ports:
        if isinstance(p, dict) and "container_port" in p:
            p = {**p, "label": port_label(box_id, p["container_port"]) or p.get("protocol") or "tcp"}
        labeled.append(p)
    return labeled
