"""Static catalog of the box_ids ctf-orchestrator knows how to host --
mirrors orchestrator/boxes/registry.py + specs/*.yaml. This is a
fallback/cache, not the only source: is_known_box_id() and the
get_box_*() helpers below also consult the orchestrator's own live
GET /boxes catalog for any box_id not in BOXES (an admin-uploaded
custom box, see POST /api/admin/boxes) so a box can go from "uploaded"
to "usable in a Challenge" without a code change or restart here.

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
    # Mirrors orchestrator/boxes/registry.py's BoxSpec.kubernetes_only.
    # The orchestrator rejects a non-kubernetes POST /instances for one
    # of these with a clean 400 -- get_box_backend() below is what
    # actually makes services/instances.py request the right backend
    # instead of silently falling back to config.DEFAULT_BACKEND
    # ("docker") and hitting that 400 on every single start attempt
    # (confirmed: this is exactly what made
    # cloudbreak-expert-k8sedge/cloudbreak-god-clusterbreak unplayable
    # through this platform until this field existed).
    kubernetes_only: bool = False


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
    # Added 2026-12 as part of the next-7-games initiative's bonus pair
    # (see NEXT-7-GAMES-PLAN.md) -- a classic PHP upload-to-webshell RCE
    # chain (GreenLeaf Florist), 10 real flags. Single front-door host,
    # HTTP only -- the whole chain is reached and escalated through the
    # web app itself, no separate SSH foothold.
    "bonus-phpshell-gateway": BoxCatalogEntry(
        "bonus-phpshell-gateway", "PHPShell Gateway", "bonus",
        ((80, "http"),), 10,
    ),
    # The platform's one VM-only box -- no orchestrator-hosted instance
    # exists for it at all (see orchestrator BoxSpec.vm_only). Built and
    # independently verified end-to-end as of 2026-12-22, all 10 flags
    # genuinely obtained against a real build (see that repo's own
    # README and LIVE-WALKTHROUGH.md). Players reach it only via that
    # repo's GitHub Releases OVA, run locally -- front_door_ports is
    # empty on purpose, there is no network-reachable instance.
    "bonus-winlogin-bypass": BoxCatalogEntry(
        "bonus-winlogin-bypass", "Windows Login Bypass", "bonus",
        (), 10,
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
        ((5000, "http"),), 10, kubernetes_only=True,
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
        ((5000, "http"),), 10, kubernetes_only=True,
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

    # --- Palimpsest Retail: an e-commerce platform's own codebase, one
    # tier climbing straight through its real commit history (MVP ->
    # relaunch -> storefront refresh -> marketplace pivot -> integrations
    # push -> platform rewrite -> identity overhaul -> production) --
    # every box a real Flask app with a genuinely different bug class,
    # not a reskin of the same vulnerability.
    "palimpsest-noob-mvp": BoxCatalogEntry(
        "palimpsest-noob-mvp", "MVP", "noob",
        ((5000, "http"), (22, "ssh")), 10,
    ),
    "palimpsest-beginner-relaunch": BoxCatalogEntry(
        "palimpsest-beginner-relaunch", "Relaunch", "beginner",
        ((5000, "http"), (22, "ssh")), 10,
    ),
    "palimpsest-intermediate-storefrontrefresh": BoxCatalogEntry(
        "palimpsest-intermediate-storefrontrefresh", "Storefront Refresh", "intermediate",
        ((5000, "http"), (22, "ssh")), 10,
    ),
    # Palimpsest's veteran tier: a real nginx front door (8080) doing a
    # genuine CL.TE request-smuggling desync, redesigned around nginx's
    # own keepalive connection pooling (the classic response-queue-
    # poisoning win condition doesn't apply to it), plus JWT alg:none
    # forgery and a real race condition via concurrent threads. 5000 is
    # the backend app port, also directly reachable for the non-
    # smuggling flags.
    "palimpsest-veteran-identityoverhaul": BoxCatalogEntry(
        "palimpsest-veteran-identityoverhaul", "Identity Overhaul", "veteran",
        ((8080, "http"), (5000, "http"), (22, "ssh")), 10,
    ),
    "palimpsest-master-marketplacepivot": BoxCatalogEntry(
        "palimpsest-master-marketplacepivot", "Marketplace Pivot", "master",
        ((5000, "http"), (22, "ssh")), 10,
    ),
    "palimpsest-expert-integrationspush": BoxCatalogEntry(
        "palimpsest-expert-integrationspush", "Integrations Push", "expert",
        ((5000, "http"), (22, "ssh")), 10,
    ),
    "palimpsest-legendary-platformrewrite": BoxCatalogEntry(
        "palimpsest-legendary-platformrewrite", "Platform Rewrite", "legendary",
        ((5000, "http"), (22, "ssh")), 10,
    ),
    # Palimpsest's capstone: the cumulative "production" box, folding
    # every prior category from all three new games into flags 1-2 plus
    # new GraphQL/cache-poisoning/NoSQL-injection/API-mass-assignment
    # and prompt-injection-against-a-self-contained-rule-based-assistant
    # content. Same nginx(8080)/backend(5000) split as veteran above.
    "palimpsest-god-production": BoxCatalogEntry(
        "palimpsest-god-production", "Production", "god",
        ((8080, "http"), (5000, "http"), (22, "ssh")), 10,
    ),

    # --- Fathomline: a maritime/shipping operator's own network and
    # protocol stack -- each tier a real, different non-HTTP protocol
    # (FTP, SNMP, SMB, DNS, Redis, SIP/MQTT/RTP, pure pcap forensics,
    # Modbus), deliberately not another web-app ladder.
    "fathomline-noob-chartserver": BoxCatalogEntry(
        "fathomline-noob-chartserver", "Chart Server", "noob",
        ((21, "ftp"), (22, "ssh")), 10,
    ),
    "fathomline-beginner-switchyard": BoxCatalogEntry(
        "fathomline-beginner-switchyard", "Switchyard", "beginner",
        ((161, "snmp"), (22, "ssh")), 10,
    ),
    "fathomline-intermediate-crewshare": BoxCatalogEntry(
        "fathomline-intermediate-crewshare", "Crew Share", "intermediate",
        ((445, "smb"), (139, "smb"), (22, "ssh")), 10,
    ),
    # Veteran tier: pure pcap forensics, no live target at all -- a real
    # Scapy-generated deterministic capture requiring genuine
    # tshark-based extraction/reassembly across 10 distinct techniques.
    # Served over plain HTTP (the capture download), no SSH foothold.
    "fathomline-veteran-incidentcapture": BoxCatalogEntry(
        "fathomline-veteran-incidentcapture", "Incident Capture", "veteran",
        ((5000, "http"),), 10,
    ),
    # Master tier: a real on-prem DNS (bind9) + SMB (Samba) box, an
    # LLMNR/NBT-NS forced-auth coercion (a "File-Check Validator"
    # service) relayed into an NTLM-relay RCE via ntlmrelayx.
    "fathomline-master-shorerelay": BoxCatalogEntry(
        "fathomline-master-shorerelay", "Shore Relay", "master",
        ((53, "dns"), (445, "smb"), (139, "smb"), (22, "ssh")), 10,
    ),
    "fathomline-expert-telemetrycache": BoxCatalogEntry(
        "fathomline-expert-telemetrycache", "Telemetry Cache", "expert",
        ((6379, "redis"), (22, "ssh")), 10,
    ),
    # Legendary tier: real Asterisk chan_sip + no-ACL mosquitto MQTT,
    # genuine DTMF-over-RTP (RFC4733/2833). RTP media for the one
    # concurrent call lives in a narrow fixed UDP range (10000-10020),
    # not individually labeled here (same treatment as any wide
    # ephemeral-style range) -- see fathomline-legendary-shiptoshore.yaml.
    "fathomline-legendary-shiptoshore": BoxCatalogEntry(
        "fathomline-legendary-shiptoshore", "Ship to Shore", "legendary",
        ((5060, "sip"), (1883, "mqtt"), (22, "ssh")), 10,
    ),
    # God capstone of Fathomline: real unauthenticated Modbus TCP
    # FC01/03/04/05/06/0x11 exploitation plus HMI command injection
    # (shell=True) on the supporting web panel. No SSH -- privesc is
    # entirely through the HMI app's own vulnerability.
    "fathomline-god-engineroom": BoxCatalogEntry(
        "fathomline-god-engineroom", "Engine Room", "god",
        ((502, "modbus"), (8080, "http")), 10,
    ),

    # --- Ironveil Systems: a cryptography/reverse-engineering vendor's
    # own product line -- every tier a real compiled daemon speaking a
    # custom binary protocol over its own raw TCP port, attacked with a
    # genuine crypto or memory-safety primitive (not a web bug), plus
    # an SSH foothold for privesc once the daemon's own flags are won.
    "ironveil-noob-fieldlink": BoxCatalogEntry(
        "ironveil-noob-fieldlink", "Fieldlink", "noob",
        ((7421, "tcp"), (22, "ssh")), 10,
    ),
    "ironveil-beginner-vaulttoken": BoxCatalogEntry(
        "ironveil-beginner-vaulttoken", "Vault Token", "beginner",
        ((7422, "tcp"), (22, "ssh")), 10,
    ),
    "ironveil-intermediate-keycycle": BoxCatalogEntry(
        "ironveil-intermediate-keycycle", "Key Cycle", "intermediate",
        ((7423, "tcp"), (22, "ssh")), 10,
    ),
    # Veteran tier: a real timing-attack HMAC-compare forgery against a
    # compiled daemon with a deliberate (and honestly disclosed)
    # dramatized per-byte delay, to make the timing side-channel
    # reliably measurable over a real network round-trip.
    "ironveil-veteran-sentinel": BoxCatalogEntry(
        "ironveil-veteran-sentinel", "Sentinel", "veteran",
        ((7444, "tcp"), (22, "ssh")), 10,
    ),
    "ironveil-master-beacon": BoxCatalogEntry(
        "ironveil-master-beacon", "Beacon", "master",
        ((7424, "tcp"), (22, "ssh")), 10,
    ),
    # Expert tier: a real CBC padding oracle against a compiled daemon.
    "ironveil-expert-securemail": BoxCatalogEntry(
        "ironveil-expert-securemail", "Securemail", "expert",
        ((7435, "tcp"), (22, "ssh")), 10,
    ),
    # Legendary tier: a genuine Hastad broadcast RSA attack (e=3, CRT +
    # integer cube root).
    "ironveil-legendary-broadcast": BoxCatalogEntry(
        "ironveil-legendary-broadcast", "Broadcast", "legendary",
        ((7443, "tcp"), (22, "ssh")), 10,
    ),
    # God capstone of Ironveil Systems: a real SHA-256 length-extension
    # attack chained into a genuine ret2win stack buffer overflow RCE.
    "ironveil-god-core": BoxCatalogEntry(
        "ironveil-god-core", "Core", "god",
        ((8900, "tcp"), (22, "ssh")), 10,
    ),

    # Pocketglass: mobile application security, a new 8-tier game. No
    # emulator anywhere -- every box is a real APK (built with the
    # actual Android SDK toolchain, no Gradle) served alongside a real
    # Flask backend; every flag comes from genuine static analysis
    # (apktool/jadx/objdump) against the served APK plus live calls to
    # the backend it's paired with.
    "pocketglass-noob-firstboot": BoxCatalogEntry(
        "pocketglass-noob-firstboot", "First Boot", "noob",
        ((5000, "http"),), 10,
    ),
    "pocketglass-beginner-sharedprefs": BoxCatalogEntry(
        "pocketglass-beginner-sharedprefs", "Shared Prefs", "beginner",
        ((5000, "http"),), 10,
    ),
    "pocketglass-intermediate-idorapi": BoxCatalogEntry(
        "pocketglass-intermediate-idorapi", "IDOR API", "intermediate",
        ((5000, "http"),), 10,
    ),
    "pocketglass-veteran-deeplink": BoxCatalogEntry(
        "pocketglass-veteran-deeplink", "Deep Link", "veteran",
        ((5000, "http"),), 10,
    ),
    "pocketglass-master-pinbreak": BoxCatalogEntry(
        "pocketglass-master-pinbreak", "Pin Break", "master",
        ((5000, "http"),), 10,
    ),
    "pocketglass-expert-nativelib": BoxCatalogEntry(
        "pocketglass-expert-nativelib", "Native Lib", "expert",
        ((5000, "http"),), 10,
    ),
    "pocketglass-legendary-walletflow": BoxCatalogEntry(
        "pocketglass-legendary-walletflow", "Wallet Flow", "legendary",
        ((5000, "http"),), 10,
    ),
    # God capstone of Pocketglass: deep-link WebView JS-bridge file
    # read leaks an internal reporting-service URL/key, pivoted through
    # that service's own SSRF past network segmentation into a full
    # admin account-takeover root flag.
    "pocketglass-god-rootchain": BoxCatalogEntry(
        "pocketglass-god-rootchain", "Root Chain", "god",
        ((5000, "http"),), 10,
    ),

    # Crateline: software supply-chain/SCA security, a new 8-tier game.
    # Crateline: software supply-chain / SCA security, all 8 tiers now
    # built, live-tested via genuine exploitation, and verified.
    "crateline-noob-confusion": BoxCatalogEntry(
        "crateline-noob-confusion", "Confusion", "noob",
        ((8000, "http"), (22, "ssh")), 10,
    ),
    "crateline-beginner-lockbypass": BoxCatalogEntry(
        "crateline-beginner-lockbypass", "Lockbypass", "beginner",
        ((8000, "http"), (22, "ssh")), 10,
    ),
    "crateline-intermediate-typosquat": BoxCatalogEntry(
        "crateline-intermediate-typosquat", "Typosquat", "intermediate",
        ((8000, "http"), (22, "ssh")), 10,
    ),
    "crateline-veteran-pipelineinject": BoxCatalogEntry(
        "crateline-veteran-pipelineinject", "Pipelineinject", "veteran",
        ((8000, "http"), (22, "ssh")), 10,
    ),
    "crateline-master-sbomgap": BoxCatalogEntry(
        "crateline-master-sbomgap", "Sbomgap", "master",
        ((8000, "http"), (22, "ssh")), 10,
    ),
    "crateline-expert-cachepoison": BoxCatalogEntry(
        "crateline-expert-cachepoison", "Cachepoison", "expert",
        ((8000, "http"), (22, "ssh")), 10,
    ),
    "crateline-legendary-signforge": BoxCatalogEntry(
        "crateline-legendary-signforge", "Signforge", "legendary",
        ((8000, "http"), (22, "ssh")), 10,
    ),
    "crateline-god-fullpipeline": BoxCatalogEntry(
        "crateline-god-fullpipeline", "Fullpipeline", "god",
        ((8000, "http"), (22, "ssh")), 10,
    ),

    # Farwatch: the one genuinely defensive (Blue Team/SOC) game on the
    # platform. Only its noob box is built so far -- same paused-build
    # checkpoint as Crateline above.
    "farwatch-noob-scanalert": BoxCatalogEntry(
        "farwatch-noob-scanalert", "Scan Alert", "noob",
        ((5000, "http"),), 10,
    ),
    "farwatch-beginner-sqlialert": BoxCatalogEntry(
        "farwatch-beginner-sqlialert", "SQLi Alert", "beginner",
        ((5000, "http"),), 10,
    ),
    "farwatch-intermediate-sprayalert": BoxCatalogEntry(
        "farwatch-intermediate-sprayalert", "Spray Alert", "intermediate",
        ((5000, "http"),), 10,
    ),
    "farwatch-veteran-tunnelwatch": BoxCatalogEntry(
        "farwatch-veteran-tunnelwatch", "Tunnel Watch", "veteran",
        ((5000, "http"),), 10,
    ),
    "farwatch-master-ruletune": BoxCatalogEntry(
        "farwatch-master-ruletune", "Rule Tune", "master",
        ((5000, "http"),), 10,
    ),
    "farwatch-expert-lateralwatch": BoxCatalogEntry(
        "farwatch-expert-lateralwatch", "Lateral Watch", "expert",
        ((5000, "http"),), 10,
    ),
    "farwatch-legendary-alertqueue": BoxCatalogEntry(
        "farwatch-legendary-alertqueue", "Alert Queue", "legendary",
        ((5000, "http"),), 10,
    ),
    "farwatch-god-fullincident": BoxCatalogEntry(
        "farwatch-god-fullincident", "Full Incident", "god",
        ((5000, "http"),), 10,
    ),

    # Ledgerfall: blockchain/smart-contract security. Each box runs its
    # own local Anvil (Foundry) devnet (8545) plus a flagd HTTP service
    # (8547) that deploys a fresh vulnerable contract per instance and
    # serves flags gated on live on-chain state.
    "ledgerfall-noob-txorigin": BoxCatalogEntry(
        "ledgerfall-noob-txorigin", "CustodyGate", "noob",
        ((8545, "rpc"), (8547, "http"), (22, "ssh")), 10,
    ),
    "ledgerfall-beginner-overflow": BoxCatalogEntry(
        "ledgerfall-beginner-overflow", "LoyaltyPoints", "beginner",
        ((8545, "rpc"), (8547, "http"), (22, "ssh")), 10,
    ),
    "ledgerfall-intermediate-reentrancy": BoxCatalogEntry(
        "ledgerfall-intermediate-reentrancy", "ReentrantVault", "intermediate",
        ((8545, "rpc"), (8547, "http"), (22, "ssh")), 10,
    ),
    "ledgerfall-veteran-delegateslot": BoxCatalogEntry(
        "ledgerfall-veteran-delegateslot", "VaultProxy", "veteran",
        ((8545, "rpc"), (8547, "http"), (22, "ssh")), 10,
    ),
    "ledgerfall-master-accesscontrol": BoxCatalogEntry(
        "ledgerfall-master-accesscontrol", "ConfigVault", "master",
        ((8545, "rpc"), (8547, "http"), (22, "ssh")), 10,
    ),
    "ledgerfall-expert-oraclemanip": BoxCatalogEntry(
        "ledgerfall-expert-oraclemanip", "LendingVault", "expert",
        ((8545, "rpc"), (8547, "http"), (22, "ssh")), 10,
    ),
    "ledgerfall-legendary-sigreplay": BoxCatalogEntry(
        "ledgerfall-legendary-sigreplay", "PointsBank", "legendary",
        ((8545, "rpc"), (8547, "http"), (22, "ssh")), 10,
    ),
    "ledgerfall-god-vaultdrain": BoxCatalogEntry(
        "ledgerfall-god-vaultdrain", "GodVault", "god",
        ((8545, "rpc"), (8547, "http"), (22, "ssh")), 10,
    ),

    # Ridgeline: automotive/embedded vehicle security, a new 8-tier game.
    # No real hardware anywhere -- every box runs on simulated vcan
    # (virtual CAN) buses + mock ECU processes (python-can). Every flag
    # comes from genuine CAN-bus/UDS exploitation: passive sniffing,
    # unauthenticated frame injection, unauthenticated UDS
    # ReadDataByIdentifier, weak UDS SecurityAccess seed-key reversal,
    # keyless-entry rolling-code replay, UDS firmware dump + static
    # backdoor-passcode discovery, a real automotive gateway
    # comfort-bus-to-safety-bus filtering-gap bug, and a full
    # engine-start capstone chaining several of the above.
    "ridgeline-noob-cansniff": BoxCatalogEntry(
        "ridgeline-noob-cansniff", "CAN Sniff", "noob",
        ((22, "ssh"),), 10,
    ),
    "ridgeline-beginner-caninject": BoxCatalogEntry(
        "ridgeline-beginner-caninject", "CAN Inject", "beginner",
        ((22, "ssh"),), 10,
    ),
    "ridgeline-intermediate-udsread": BoxCatalogEntry(
        "ridgeline-intermediate-udsread", "UDS Read", "intermediate",
        ((22, "ssh"),), 10,
    ),
    "ridgeline-veteran-seedkey": BoxCatalogEntry(
        "ridgeline-veteran-seedkey", "Seed Key", "veteran",
        ((22, "ssh"),), 10,
    ),
    "ridgeline-master-rollingcode": BoxCatalogEntry(
        "ridgeline-master-rollingcode", "Rolling Code", "master",
        ((22, "ssh"),), 10,
    ),
    "ridgeline-expert-firmwaredump": BoxCatalogEntry(
        "ridgeline-expert-firmwaredump", "Firmware Dump", "expert",
        ((22, "ssh"),), 10,
    ),
    # Two-host box (headunit front door + an internal-only gateway host
    # the player never gets SSH to) -- front_door_ports only lists what
    # the player actually connects to directly.
    "ridgeline-legendary-gatewaybypass": BoxCatalogEntry(
        "ridgeline-legendary-gatewaybypass", "Gateway Bypass", "legendary",
        ((22, "ssh"),), 10,
    ),
    "ridgeline-god-enginestart": BoxCatalogEntry(
        "ridgeline-god-enginestart", "Engine Start", "god",
        ((22, "ssh"),), 10,
    ),
    # Coreburn (Fenwick Systems pwn ladder): real compiled network
    # services with mitigations toggled on tier by tier. Second
    # exposed port is the read-only HTTP download of the challenge
    # binary itself, not a management/SSH port.
    "coreburn-noob-shellcode": BoxCatalogEntry(
        "coreburn-noob-shellcode", "Shellcode", "noob",
        ((7601, "tcp"), (7701, "http")), 10,
    ),
    "coreburn-beginner-retlibc": BoxCatalogEntry(
        "coreburn-beginner-retlibc", "Ret2libc", "beginner",
        ((7602, "tcp"), (7702, "http")), 10,
    ),
    "coreburn-intermediate-formatleak": BoxCatalogEntry(
        "coreburn-intermediate-formatleak", "Format Leak", "intermediate",
        ((7603, "tcp"), (7703, "http")), 10,
    ),
    "coreburn-veteran-infoleak": BoxCatalogEntry(
        "coreburn-veteran-infoleak", "Info Leak", "veteran",
        ((7604, "tcp"), (7704, "http")), 10,
    ),
    "coreburn-master-heapshift": BoxCatalogEntry(
        "coreburn-master-heapshift", "Heap Shift", "master",
        ((7605, "tcp"), (7705, "http")), 10,
    ),
    "coreburn-expert-useafterfree": BoxCatalogEntry(
        "coreburn-expert-useafterfree", "Use After Free", "expert",
        ((7606, "tcp"), (7706, "http")), 10,
    ),
    "coreburn-legendary-tcachepoison": BoxCatalogEntry(
        "coreburn-legendary-tcachepoison", "Tcache Poison", "legendary",
        ((7607, "tcp"), (7707, "http")), 10,
    ),
    "coreburn-god-allhardened": BoxCatalogEntry(
        "coreburn-god-allhardened", "All Hardened", "god",
        ((7608, "tcp"), (7708, "http")), 10,
    ),
    # Afterimage (Latchkey Forensics DFIR ladder): pure artifact
    # analysis, no live exploitation anywhere. Every box's only
    # "front door" is a plain static-file download page -- the 5000
    # port just serves the forensic artifact(s) for the tier.
    "afterimage-noob-slackspace": BoxCatalogEntry(
        "afterimage-noob-slackspace", "First Image", "noob",
        ((5000, "http"),), 10,
    ),
    "afterimage-beginner-browserprint": BoxCatalogEntry(
        "afterimage-beginner-browserprint", "Browser Print", "beginner",
        ((5000, "http"),), 10,
    ),
    "afterimage-intermediate-eventlog": BoxCatalogEntry(
        "afterimage-intermediate-eventlog", "Event Horizon", "intermediate",
        ((5000, "http"),), 10,
    ),
    "afterimage-veteran-authlog": BoxCatalogEntry(
        "afterimage-veteran-authlog", "Root Cause", "veteran",
        ((5000, "http"),), 10,
    ),
    "afterimage-expert-malwaretriage": BoxCatalogEntry(
        "afterimage-expert-malwaretriage", "Static Triage", "expert",
        ((5000, "http"),), 10,
    ),
    "afterimage-master-memdump": BoxCatalogEntry(
        "afterimage-master-memdump", "Live Memory", "master",
        ((5000, "http"),), 10,
    ),
    "afterimage-legendary-timeline": BoxCatalogEntry(
        "afterimage-legendary-timeline", "Three Clocks", "legendary",
        ((5000, "http"),), 10,
    ),
    "afterimage-god-fullcase": BoxCatalogEntry(
        "afterimage-god-fullcase", "The Full Case", "god",
        ((5000, "http"),), 10,
    ),
}

# God is each game's final/hardest capstone, Legendary one step below it
# -- confirmed explicitly by the user, not the order the original 8
# Halcyon boxes happened to be *built* in. Swapped from the original
# ["...", "god", "legendary", ...] (which predates that confirmation) so
# every game's display order is consistent, including Halcyon Protocol's
# own existing legendary-ferrymans-relay/god-the-ferryman pair.
TIER_ORDER = ["noob", "beginner", "intermediate", "veteran", "master", "expert", "legendary", "god", "bonus"]


def _live_only_box_ids() -> set[str]:
    """box_ids the orchestrator knows about (GET /boxes) that have no
    BOXES entry -- i.e. admin-uploaded custom boxes. Best-effort: a
    temporarily-unreachable orchestrator resolves to an empty set
    (fails closed) rather than raising, so it never turns a normal
    challenge-creation/instance-start request into a 500."""
    from . import orchestrator_client

    try:
        entries = orchestrator_client.list_boxes()
    except Exception:
        return set()
    live_ids = set()
    for b in entries or []:
        box_id = b.get("box_id") if isinstance(b, dict) else None
        if isinstance(box_id, str) and box_id:
            live_ids.add(box_id)
    return live_ids - BOXES.keys()


def is_known_box_id(box_id: str) -> bool:
    return box_id in BOXES or box_id in _live_only_box_ids()


def get_box_display_name(box_id: str) -> str:
    entry = BOXES.get(box_id)
    return entry.display_name if entry is not None else box_id


def get_box_tier(box_id: str) -> str:
    entry = BOXES.get(box_id)
    return entry.tier if entry is not None else "bonus"


def get_box_backend(box_id: str) -> str | None:
    """None means "let the orchestrator use its own default" (docker) --
    the right answer for every box except the handful whose whole
    challenge is only exploitable against a real Kubernetes API
    (RBAC/ServiceAccount-token abuse has no Docker equivalent). A
    custom admin-uploaded box (no BOXES entry) can never be one of
    these -- box upload only ever builds a Dockerfile, see
    boxes/upload.py -- so there's nothing to look up live for it."""
    entry = BOXES.get(box_id)
    if entry is not None and entry.kubernetes_only:
        return "kubernetes"
    return None


def box_ids_sorted_by_tier() -> list[str]:
    return sorted(BOXES, key=lambda b: TIER_ORDER.index(BOXES[b].tier))


def all_box_ids_sorted_by_tier() -> list[str]:
    """Like box_ids_sorted_by_tier, but also includes admin-uploaded
    custom boxes known only to the orchestrator's live catalog -- those
    have no curated tier, so they're appended last, sorted by box_id."""
    return box_ids_sorted_by_tier() + sorted(_live_only_box_ids())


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
