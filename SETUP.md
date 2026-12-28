# Setup Guide — ctf-platform

## 0. What you're setting up

`ctf-platform` is the player- and admin-facing side of a CTF event:
team self-registration, games/challenges, flag submission, the live
scoreboard, and an admin dashboard. It never touches Docker directly --
it talks over plain HTTP to a sibling service,
[`ctf-orchestrator`](https://github.com/A3lxq/CTF-orchestrator), which
owns actually provisioning each team's per-box container instances.
You don't need to understand or even clone that repo yourself for
either setup path below -- both handle it for you.

Two ways to get both services running, pick whichever fits:

| | Option A: Docker | Option B: Native script |
|---|---|---|
| What you need installed | Docker + Compose, **Linux** | Python 3.11+, git, Docker |
| What it does | Builds + runs both services as containers, both on `network_mode: host` | Clones the orchestrator repo as a sibling, sets up two venvs, runs both as background processes |
| Good for | Most people, a fresh Linux VPS | Already have a Python workflow, don't want the orchestrator container holding real `docker.sock` access, or aren't on Linux |

**Why `network_mode: host`, and why Option A is Linux-only**: the
orchestrator's own readiness check connects to each new box instance's
published port to confirm it's actually answering before calling it
"running" -- on the default bridge network, the orchestrator
container's own `127.0.0.1` is itself, not the real host, so every box
instance (a sibling container on the real host daemon, created via the
socket mount) would be unreachable from inside it and every single
provision would fail. Host networking makes the container's network
stack identical to the real host's, exactly matching how this same code
already behaves when run natively. Docker Desktop (Mac/Windows) doesn't
support true host networking the same way Linux does -- use Option B on
those platforms.

Both generate random admin credentials and a session secret for you on
first run, build every box image, start both services, and print a URL
+ login when they're ready. Neither needs you to separately clone
`ctf-orchestrator` -- Option A builds it straight from its own GitHub
repo as a Docker build context; Option B clones it as a sibling
directory automatically.

## 1a. Option A: Docker

```bash
git clone https://github.com/A3lxq/ctf-platform.git
cd ctf-platform
./scripts/start-compose.sh
```

First run builds everything (including all 8 box images) and can take
several minutes. Rerunning is fast -- it reuses the Docker build cache
and the same generated credentials. Stop everything with
`docker compose down` (your data stays in the named volumes; add `-v`
to also wipe it).

**What this grants the orchestrator container**: the real host's
`/var/run/docker.sock`, bind-mounted in. Every container it creates
(box instances, Legendary's nested Docker daemons) lands on your real
host's Docker daemon, not inside the container -- `docker ps` on the
host will show them. This is effectively root-equivalent host access
for that one container, the same trade-off any Docker-in-Docker CI
runner already accepts. If that's not a trade-off you want to make,
use Option B instead.

## 1b. Option B: native script

```bash
git clone https://github.com/A3lxq/ctf-platform.git
cd ctf-platform
./scripts/quickstart.sh
```

This clones `ctf-orchestrator` as `../ctf-orchestrator` (a sibling of
this repo) if it isn't already there, sets up a venv for each, builds
every box image, and starts both as background processes. Stop
everything with `./scripts/stop.sh`.

**This path does not use `.env` at all** -- `.env`/`.env.example` only
exist for Option A (Docker Compose reads `.env` automatically). If
you've run `quickstart.sh` and go looking for a `.env` file to edit,
you won't find one; that's expected, not a bug. Option B generates its
own file instead, **`.quickstart-secrets`**, in this repo's root, the
first time you run it -- open that one to change the admin password,
public address, or either secret. It's a plain `KEY=value` file,
sourced by the script on every run; edit it, then run
`./scripts/stop.sh` followed by `./scripts/quickstart.sh` to pick up
the change -- the script doesn't stop any already-running instance
itself, so re-running it without stopping first just leaves the old
process (and your old settings) bound to the port and silently fails
to start the new one.

## 1c. Firewall: open the box instance port range

Either setup path binds each player's box instance directly on this
host's network interface, in the range `ORCHESTRATOR_PORT_POOL_START`-
`ORCHESTRATOR_PORT_POOL_END` (default **20000-29999**) -- this happens
the same way whether the orchestrator itself is containerized or
native, and is **not** something Docker Compose's own port publishing
controls (box containers are created directly on the real host daemon,
each with its own `-p` binding, independent of whatever the orchestrator
service itself declares). If this host has a firewall, open that range:

```bash
sudo ufw allow 20000:29999/tcp   # or your firewall's equivalent
```

## 2. The one setting you must get right: the public address

Both scripts try to auto-detect this host's public IP (`curl
ifconfig.me`) and fall back to `127.0.0.1` with a warning if that
fails. **If players will connect from anywhere other than this exact
machine, make sure it's actually set correctly** -- Option A in
`.env`'s `PUBLIC_ADDRESS`, Option B in `.quickstart-secrets`'s
`PUBLIC_ADDRESS` -- then rerun the script. Getting this wrong doesn't
error anywhere obvious: every player's browser just silently tries to
reach their own box instance at *their own* localhost instead of your
server, breaking every single box connection at once.

## 3. First login

Both scripts print the admin username/password once, at the end of a
successful run, and again on every rerun (same credentials, read back
from the saved secrets file / `.env`). Log in at `http://<your
address>:9200/admin/login`, create a game, add a challenge or two, hit
Start. Players register themselves at `/register` -- no invite or
approval step, by design (see the main project history for why).

## 4. (Optional) Persistent production hosting with systemd

The quickstart scripts above are meant for "try it" / "demo it" --
background processes tied to your shell session (Option B) or a
Compose stack you manage by hand. For a VPS you want to keep running
after you log out:

- **Docker path**: `docker compose up -d` already runs detached and
  each service has `restart: unless-stopped` -- enabling Docker itself
  to start on boot (`sudo systemctl enable docker`) is enough.
- **Native path**: install the two systemd unit templates, one per
  repo -- `ctf-orchestrator/deploy/ctf-orchestrator.service` and
  `ctf-platform/deploy/ctf-platform.service`. Each has `<USER>` and
  path placeholders to fill in, plus a `deploy.env` file you create
  yourself (same variables `.quickstart-secrets` already generated for
  you -- copy them over). Then:
  ```bash
  sudo cp ctf-orchestrator/deploy/ctf-orchestrator.service /etc/systemd/system/
  sudo cp ctf-platform/deploy/ctf-platform.service /etc/systemd/system/
  sudo systemctl daemon-reload
  sudo systemctl enable --now ctf-orchestrator ctf-platform
  ```
  A real public deployment also wants a reverse proxy terminating TLS
  in front of port 9200 -- see "Security / HTTPS in production" below
  for the included Caddy config -- and the box instance port range
  (default 20000-29999) open in your firewall for direct player
  connections, which stays outside the scope of either the unit files
  or the reverse proxy.

## 4a. Security / HTTPS in production

By default (both setup paths, out of the box) this app runs exactly
like every other "try it" deployment above: plain HTTP, no HSTS, a
session cookie without the `Secure` flag, and `/docs`/`/redoc`/
`/openapi.json` all publicly browsable. That's fine for local dev/demo
use, where there's no TLS to require in the first place.

For a real public deployment, set `APP_ENV=production` (Option A:
in `.env`; Option B: `quickstart.sh` defaults to `development` for its
own plain-HTTP startup, but reads an already-exported `APP_ENV` or one
set in `.quickstart-secrets` first, so either works -- or your own
environment if running natively without either script). **Don't set
this until a TLS-terminating reverse proxy is actually in front of
:9200** (see the Caddy setup just below) -- otherwise the session
cookie gets marked `Secure` with no HTTPS underneath it, and browsers
silently refuse to store/resend it, so logins 200 but never persist.
With `APP_ENV=production` set, the app:

- Sends `Strict-Transport-Security` on every response.
- Marks the session cookie `Secure` (in addition to the `HttpOnly` +
  `SameSite=Lax` it already always sends).
- Disables `/docs`, `/redoc`, and `/openapi.json` entirely (404) --
  they stay enabled in dev.

None of that does anything useful without something actually
terminating HTTPS in front of port 9200 -- that's what
**`deploy/Caddyfile`** is for. It gets you a real Let's Encrypt
certificate automatically; you only need to point this host's DNS at
itself and make sure ports 80/443 are reachable. Run it either
standalone (`caddy run --config deploy/Caddyfile`) or, if you're on
the Docker Compose path, as an opt-in Compose profile:
```bash
docker compose --profile tls up -d
```
(it's opt-in on purpose -- plain `docker compose up` stays HTTP-only,
so a dev/demo run never attempts a certificate request it can't
satisfy). Edit `deploy/Caddyfile` first and replace the placeholder
domain with your own.

**Security headers**: every response (production or dev, these aren't
gated on `APP_ENV`) now includes a restrictive `Content-Security-Policy`
(`frame-ancestors 'none'`), `X-Frame-Options: DENY`,
`X-Content-Type-Options: nosniff`, `Referrer-Policy:
strict-origin-when-cross-origin`, and a locked-down `Permissions-Policy`
-- mainly closing off clickjacking (framing this site in another
page), MIME-sniffing, and unnecessary browser feature access.

## 4b. Securing a public VPS deployment

Everything in 4a (TLS, HSTS, the `Secure` cookie, disabled API docs)
protects the app itself. It does **not** protect anything else the VPS
can reach. This section is about that second problem, which matters
more here than for a typical web app: every box this platform runs is
**intentionally vulnerable on purpose** -- that's the whole point of a
CTF challenge -- so "a player breaks out of their challenge container
onto the host, or onto whatever else that host can reach" is a real
failure mode this industry has hit before, not a hypothetical. Treat
the VPS as hostile territory from the moment it's public, and design
outward from there.

- **Don't put the VPS on the same network as anything you actually
  care about.** If you manage it over Tailscale (or any other mesh
  VPN) from a personal machine, that mesh is flat by default -- every
  node can reach every other node unless you've written ACLs saying
  otherwise. A compromised VPS on the same tailnet as your laptop or
  home network is a pivot point, not a contained incident. Write a
  Tailscale ACL (or your mesh's equivalent) that lets your own admin
  device reach the VPS, and denies the VPS from ever initiating a
  connection anywhere else on the tailnet. If you don't need remote
  admin access badly enough to justify that work, don't join the VPS
  to the mesh at all -- SSH with a key is enough to administer it.
- **Run the whole stack self-contained on the VPS** -- `ctf-platform`,
  `ctf-orchestrator`, and every box, all on that one machine (or a
  cluster dedicated entirely to this). Don't split it across "boxes on
  the VPS, orchestrator back on a home machine" or anything similar --
  that just recreates the same flat-network problem through a
  different link.
- **Only `ctf-platform`'s port (9200, or 443 in front of Caddy) should
  ever face the public internet.** `ctf-orchestrator` binds to
  `127.0.0.1` by default -- leave it there. It should never get a
  public or even tailnet-reachable address; nothing but `ctf-platform`
  on the same host needs to reach it. The box instance port range
  (`ORCHESTRATOR_PORT_POOL_START`-`_END`, default 20000-29999) is
  necessarily public -- that's players' actual gameplay traffic -- but
  it should be the *only* other thing your firewall allows in.
- **Assume a box container will be broken out of, not just solved.**
  The orchestrator already isolates each instance at the network layer
  (its own bridge network / Kubernetes namespace+NetworkPolicy), but
  that protects *other teams* from each other -- it doesn't by itself
  stop an escape from reaching the host or the orchestrator's own
  control plane. Before going public:
  - Confirm (don't assume) that box containers/pods genuinely cannot
    reach the orchestrator's API, the Docker socket, or the Kubernetes
    API server over the network -- a NetworkPolicy or firewall rule
    you've actually tested beats one you've only read.
  - Add default-deny egress for box containers beyond what the
    challenge itself needs -- in particular, block RFC1918 ranges,
    any VPN/mesh subnet the host itself is on, and the cloud metadata
    endpoint (`169.254.169.254`), all classic escape-to-pivot targets.
  - Prefer rootless containers, and a stronger sandbox than plain
    `runc` (gVisor, Kata Containers) for anything facing the open
    internet, if your box images tolerate it -- this is the actual
    answer to "what if someone escapes the container," as opposed to
    "what if someone just solves the intended challenge."
  - If running the Kubernetes backend, don't share that cluster with
    any workload that isn't part of this CTF. A node pool or cluster
    dedicated entirely to box instances means a container escape stays
    contained to "other CTF infrastructure," not "whatever else that
    cluster happened to be running."
- **Basic VPS hygiene, same as any public host**: SSH key-only (no
  password auth), the system patched, and a firewall that denies
  everything except 80/443 (if using Caddy), the box port range, and
  your own admin SSH/mesh access -- nothing else. Keep a fast way to
  pull the VPS off the network entirely (disable its mesh interface,
  or drop its firewall to deny-all) if monitoring turns up something
  that looks like a host-level compromise rather than ordinary
  challenge-solving traffic.

None of this is a one-time checklist you finish and forget -- it's the
operating assumption for running adversarial code on purpose. Revisit
it before every new public event, not just the first one.

## 5. Running the test suites

See `tests/` -- `test_phase_a_core.py` through `test_phase_c_scoreboard_admin.py`
need a running `ctf-platform` instance (`PLATFORM_TEST_URL`, default
`http://127.0.0.1:9200`); `test_phase_b_orchestrator_integration.py`
additionally needs a real orchestrator with `noob-orientation-server`
built. All of them register real teams -- bump
`PLATFORM_REGISTER_RATE_LIMIT_MAX_ATTEMPTS` if running them repeatedly
against the same server within a few minutes (the default anti-abuse
rate limit is 5 registrations per 10 minutes per IP, and the test
suites' own registrations count against it same as any real one).

## Resetting between runs

```bash
# Docker path
docker compose down -v   # -v also wipes the named volumes (both DBs + uploaded images)

# Native path -- ./scripts/reset.sh does the steps below for you (stops
# both services, wipes both databases, restarts), with a
# type-"yes"-to-confirm prompt first since it's destructive:
#   ./scripts/reset.sh                       # keeps .quickstart-secrets (same admin login after)
#   ./scripts/reset.sh --wipe-secrets        # also regenerates admin password/secrets
#   ./scripts/reset.sh --no-restart          # leaves it stopped instead of restarting
#   ./scripts/reset.sh --yes                 # skips the confirmation prompt (for scripting)
# Equivalent by hand:
./scripts/stop.sh
rm -f platform.db ../ctf-orchestrator/orchestrator.db
rm -f .quickstart-secrets   # also forces fresh admin credentials next run
```

## Something went wrong

- **"ctf-platform did not come up" / "orchestrator did not come up"**:
  check `.quickstart-orchestrator.log` / `.quickstart-platform.log`
  (native) or `docker compose logs` (Docker) for the actual error.
- **Every box connection fails for players but works for you**: almost
  always the public-address setting above.
- **`docker compose up` build fails pulling from GitHub**: the
  orchestrator image builds directly from
  `https://github.com/A3lxq/CTF-orchestrator.git#master` as a live git
  context -- needs outbound HTTPS access to github.com from wherever
  you're running `docker compose build`, and the orchestrator repo's
  own `Dockerfile` present on that branch.
- Anything box-specific (stale containers, disk space,
  `docker:27-dind-rootless` failing) -- see
  `ctf-orchestrator/SETUP.md`'s own Troubleshooting section, which this
  platform inherits unchanged since it's the same underlying boxes.
