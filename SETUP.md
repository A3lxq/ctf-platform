# Setup Guide — ctf-platform

`ctf-platform` is the player/admin side of a CTF event: registration,
games/challenges, flag submission, scoreboard, admin dashboard. It talks
over plain HTTP to a sibling service,
[`ctf-orchestrator`](https://github.com/A3lxq/CTF-orchestrator), which
provisions each team's box containers. You don't need to clone that repo
yourself — both setup paths below do it for you.

## 1. Pick a setup path

| | Option A: Docker | Option B: Native script |
|---|---|---|
| Needs | Docker + Compose, **Linux** | Python 3.11+, git, Docker |
| Config file | `.env` | `.quickstart-secrets` |
| Good for | Most people, a fresh Linux VPS | Not on Linux, or don't want the orchestrator container holding `docker.sock` |

**Pick one — the two paths use different config files and don't share
state.** If you run Option B and go looking for `.env`, you won't find
one; that's expected, not a bug. Each path's own section below covers
everything you need — you never have to read the other one.

**Why Option A needs Linux**: it runs both services with
`network_mode: host`, which Docker Desktop (Mac/Windows) doesn't fully
support. Host networking is required because the orchestrator's
readiness check connects to each new box instance on the real host's
network — on the default bridge network the container's `127.0.0.1` is
itself, not the host, so every box would be unreachable and every
provision would fail.

## 2a. Option A: Docker

```bash
git clone https://github.com/A3lxq/ctf-platform.git
cd ctf-platform
./scripts/start-compose.sh
```

First run builds everything (including all box images) and can take
several minutes; reruns are fast. It generates `.env` with random admin
credentials and a session secret on first run if one doesn't already
exist — edit `.env` any time and rerun to pick up changes. Stop with
`docker compose down` (data stays in named volumes; add `-v` to also
wipe it).

**Grants the orchestrator container real root-equivalent host access**
(it bind-mounts `/var/run/docker.sock` so every box container it
creates lands on your real host's Docker daemon, not inside the
container). Same trade-off any Docker-in-Docker CI runner accepts. If
you don't want that, use Option B instead.

## 2b. Option B: native script

```bash
git clone https://github.com/A3lxq/ctf-platform.git
cd ctf-platform
./scripts/quickstart.sh
```

Clones `ctf-orchestrator` as `../ctf-orchestrator` (a sibling of this
repo) if it isn't already there, sets up a venv for each, builds every
box image, and starts both as background processes. On first run it
generates **`.quickstart-secrets`** in this repo's root — open that
file any time to change the admin password, public address, or either
secret. It's a plain `KEY=value` file, sourced by the script on every
run. After editing it:

```bash
./scripts/stop.sh
./scripts/quickstart.sh
```

(the script doesn't stop an already-running instance itself — if you
edit the file and just rerun without stopping first, the old process
stays bound to the port with your old settings, and the new one
silently fails to start).

## 3. Open the box instance port range

Both paths bind each player's box instance directly on this host's
network interface, in the range `ORCHESTRATOR_PORT_POOL_START`–`_END`
(default **20000–29999**) — independent of whatever Docker Compose
itself publishes. If this host has a firewall, open that range:

```bash
sudo ufw allow 20000:29999/tcp   # or your firewall's equivalent
```

## 4. Set the public address (if players aren't all on this machine)

Both setup paths try to auto-detect this host's public IP and fall
back to `127.0.0.1` with a warning if that fails. **If any player will
connect from anywhere other than this exact machine, double check
this is right**: `PUBLIC_ADDRESS` in `.env` (Option A) or
`.quickstart-secrets` (Option B), then rerun the script. Getting this
wrong doesn't error anywhere obvious — every player's browser just
silently tries to reach their own box instance at *their own*
localhost, breaking every box connection at once.

## 5. First login

Both scripts print the admin username/password at the end of every
run (same credentials, read back from `.env`/`.quickstart-secrets`).
Log in at `http://<your address>:9200/admin/login`, create a game, add
a challenge or two, hit Start. Players register themselves at
`/register` — no invite or approval step, by design.

## 6. Going to production

### 6a. Set `APP_ENV=production` — but only once TLS is in front

By default, both paths run plain HTTP: no HSTS, no `Secure` cookie
flag, and `/docs`/`/redoc`/`/openapi.json` are all publicly browsable.
That's fine for local dev/demo. For a real public deployment, set
`APP_ENV=production`:

- **Option A**: add/uncomment `APP_ENV=production` in `.env`, then
  `docker compose up -d` to apply it.
- **Option B**: `.quickstart-secrets` already has a commented-out
  `#APP_ENV=production` line (added by `quickstart.sh` on generation) —
  uncomment it, then `./scripts/stop.sh && ./scripts/quickstart.sh`.

**Do not set this until a TLS-terminating reverse proxy is actually in
front of :9200** (see 6b right below) — otherwise the session cookie
gets marked `Secure` with no HTTPS underneath it, and browsers silently
refuse to store/resend it, so logins return 200 but never persist.

With it set, the app sends `Strict-Transport-Security`, marks the
session cookie `Secure`, and disables `/docs`/`/redoc`/`/openapi.json`
(404 instead).

### 6b. Put TLS in front with Caddy

`deploy/Caddyfile` gets you a real Let's Encrypt certificate
automatically — point this host's DNS at itself, open ports 80/443,
and edit `deploy/Caddyfile` to replace the placeholder domain with your
own. Run it standalone:

```bash
caddy run --config deploy/Caddyfile
```

or, on the Docker path, as an opt-in Compose profile (plain
`docker compose up` stays HTTP-only on purpose, so a dev run never
attempts a certificate request it can't satisfy):

```bash
docker compose --profile tls up -d
```

### 6c. Keep it running after you log out (systemd)

- **Docker path**: `docker compose up -d` already runs detached with
  `restart: unless-stopped` on each service — just make sure Docker
  itself starts on boot (`sudo systemctl enable docker`).
- **Native path**: install the two systemd unit templates (one per
  repo) — `ctf-orchestrator/deploy/ctf-orchestrator.service` and
  `ctf-platform/deploy/ctf-platform.service`. Each has `<USER>`/path
  placeholders to fill in. `quickstart.sh` already generated each
  repo's `deploy.env` for you (once, on first run) — no need to
  hand-copy anything from `.quickstart-secrets`; just uncomment
  `APP_ENV=production` in `ctf-platform/deploy.env` once 6b's reverse
  proxy is actually in front of :9200. Then:
  ```bash
  sudo cp ctf-orchestrator/deploy/ctf-orchestrator.service /etc/systemd/system/
  sudo cp ctf-platform/deploy/ctf-platform.service /etc/systemd/system/
  sudo systemctl daemon-reload
  sudo systemctl enable --now ctf-orchestrator ctf-platform
  ```
  Still needs 6b's reverse proxy in front, and 3's firewall rule for the
  box port range — neither is handled by the unit files themselves.

### 6d. Securing a public VPS — beyond just the app

6a–6c protect the app itself. They don't protect anything else the VPS
can reach, which matters more here than for a typical web app: every
box this platform runs is **intentionally vulnerable on purpose**. A
player breaking out of their challenge container onto the host (or
onto whatever else the host can reach) is a real failure mode, not
hypothetical. Before going public:

- **Don't put the VPS on the same network as anything you care about.**
  A mesh VPN (Tailscale etc.) is flat by default — write an ACL that
  lets only your own admin device reach the VPS, and denies the VPS
  from initiating connections anywhere else on the mesh. If you don't
  need that badly enough to set up ACLs, don't join the mesh at all —
  SSH with a key is enough to administer it.
- **Run the whole stack self-contained on the VPS** (or a cluster
  dedicated entirely to this) — don't split boxes and orchestrator
  across machines; that just recreates the same flat-network problem.
- **Only `ctf-platform`'s port (9200, or 443 behind Caddy) should ever
  face the public internet.** `ctf-orchestrator` binds to `127.0.0.1`
  by default — leave it there; nothing but `ctf-platform` on the same
  host needs to reach it. The box port range is necessarily public
  (that's gameplay traffic) — it should be the only other thing your
  firewall allows in.
- **Assume a box container will be broken out of, not just solved.**
  The orchestrator isolates instances at the network layer (bridge
  network / k8s namespace+NetworkPolicy), which protects other teams
  from each other — it doesn't by itself stop an escape reaching the
  host or the orchestrator's control plane. Before going public:
  confirm (don't assume) box containers genuinely can't reach the
  orchestrator API, the Docker socket, or the Kubernetes API server;
  add default-deny egress beyond what each challenge needs (block
  RFC1918 ranges, any VPN/mesh subnet, and the cloud metadata endpoint
  `169.254.169.254`); prefer rootless containers and a stronger sandbox
  (gVisor, Kata) if your images tolerate it; and if using the
  Kubernetes backend, don't share that cluster with anything outside
  this CTF.
- **Basic VPS hygiene**: SSH key-only, system patched, firewall denies
  everything except 80/443, the box port range, and your own admin
  access. Keep a fast way to pull the VPS off the network if monitoring
  turns up a host-level compromise rather than ordinary challenge
  traffic.

Revisit this before every event, not just the first one.

## 7. Running the test suites

See `tests/` — `test_phase_a_core.py` through
`test_phase_c_scoreboard_admin.py` need a running `ctf-platform`
instance (`PLATFORM_TEST_URL`, default `http://127.0.0.1:9200`);
`test_phase_b_orchestrator_integration.py` additionally needs a real
orchestrator with `noob-orientation-server` built. All of them register
real teams — bump `PLATFORM_REGISTER_RATE_LIMIT_MAX_ATTEMPTS` if running
them repeatedly against the same server within a few minutes (the
default anti-abuse limit is 5 registrations per 10 minutes per IP, and
test registrations count against it same as real ones).

## 8. Resetting between runs

```bash
# Docker path
docker compose down -v   # -v also wipes the named volumes (both DBs + uploaded images)

# Native path -- ./scripts/reset.sh does this for you (stops both
# services, wipes both databases, restarts), with a type-"yes" prompt
# first since it's destructive:
./scripts/reset.sh                    # keeps .quickstart-secrets (same admin login after)
./scripts/reset.sh --wipe-secrets     # also regenerates admin password/secrets
./scripts/reset.sh --no-restart       # leaves it stopped instead of restarting
./scripts/reset.sh --wipe-docker      # also removes leftover box containers/networks
./scripts/reset.sh --yes              # skips the confirmation prompt (for scripting)
```

## Something went wrong

- **"ctf-platform did not come up" / "orchestrator did not come up"**:
  check `.quickstart-orchestrator.log` / `.quickstart-platform.log`
  (native) or `docker compose logs` (Docker) for the actual error.
- **Every box connection fails for players but works for you**: almost
  always the public-address setting (step 4).
- **Logins return 200 but never seem to log you in**: you probably set
  `APP_ENV=production` without a TLS proxy actually in front yet — see
  6a.
- **`docker compose up` build fails pulling from GitHub**: the
  orchestrator image builds directly from
  `https://github.com/A3lxq/CTF-orchestrator.git#master` as a live git
  build context — needs outbound HTTPS access to github.com from
  wherever you run `docker compose build`.
- Anything box-specific (stale containers, disk space,
  `docker:27-dind-rootless` failing) — see `ctf-orchestrator/SETUP.md`'s
  own Troubleshooting section; this platform uses the same boxes.
