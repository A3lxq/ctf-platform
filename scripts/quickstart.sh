#!/usr/bin/env bash
# Native (non-Docker) one-command setup: clones ctf-orchestrator as a
# sibling directory if it isn't already there, sets up both venvs,
# builds every box image, generates secrets once (reused on rerun),
# starts both services in the background, and prints the URL + admin
# credentials. Companion to ./scripts/stop.sh, and to
# ./scripts/start-compose.sh for the Docker alternative -- see SETUP.md
# for the trade-offs between the two.
#
# Also asks (once, then persisted in .quickstart-secrets like
# everything else here) which RuntimeBackend new box instances use:
# Docker (default -- simplest, single host) or Kubernetes (needs an
# existing cluster + kubeconfig access). Pass --backend=docker|kubernetes
# (and, for Kubernetes, --k8s-context=NAME / --k8s-pod-cidr=CIDR) to
# skip the prompt for a non-interactive/automated install.
set -euo pipefail

PLATFORM_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ORCHESTRATOR_ROOT="$(dirname "$PLATFORM_ROOT")/ctf-orchestrator"
SECRETS_FILE="$PLATFORM_ROOT/.quickstart-secrets"
PIDS_FILE="$PLATFORM_ROOT/.quickstart.pids"
ORCHESTRATOR_LOG="$PLATFORM_ROOT/.quickstart-orchestrator.log"
PLATFORM_LOG="$PLATFORM_ROOT/.quickstart-platform.log"

BACKEND_ARG=""
K8S_CONTEXT_ARG=""
K8S_POD_CIDR_ARG=""
for arg in "$@"; do
    case "$arg" in
        --backend=*) BACKEND_ARG="${arg#*=}" ;;
        --k8s-context=*) K8S_CONTEXT_ARG="${arg#*=}" ;;
        --k8s-pod-cidr=*) K8S_POD_CIDR_ARG="${arg#*=}" ;;
        *)
            echo "Unknown option: $arg" >&2
            echo "Usage: $0 [--backend=docker|kubernetes] [--k8s-context=NAME] [--k8s-pod-cidr=CIDR]" >&2
            exit 1
            ;;
    esac
done
if [[ -n "$BACKEND_ARG" && "$BACKEND_ARG" != "docker" && "$BACKEND_ARG" != "kubernetes" ]]; then
    echo "Invalid --backend value '$BACKEND_ARG' (must be docker or kubernetes)" >&2
    exit 1
fi

echo "==> ctf-platform quickstart"

# 1. Fetch the sibling orchestrator repo if it isn't already checked out.
if [[ ! -d "$ORCHESTRATOR_ROOT" ]]; then
    echo "==> Cloning ctf-orchestrator to $ORCHESTRATOR_ROOT"
    # --recurse-submodules is NOT optional: every box added since the
    # "every new box gets its own repo" convention (all 16
    # domainzero-*/cloudbreak-* boxes, plus domainzero-legendary-
    # domainfall etc.) lives in boxes-src/ as a git submodule. Without
    # this flag those directories clone in empty, and build_boxes.sh's
    # own Dockerfile-presence check silently skips them -- no error,
    # no entry in either the Built or FAILED summary, just absent.
    git clone --recurse-submodules https://github.com/A3lxq/CTF-orchestrator.git "$ORCHESTRATOR_ROOT"
else
    echo "==> Found existing ctf-orchestrator at $ORCHESTRATOR_ROOT (not touching it -- pull manually if you want updates)"
fi

# Self-healing regardless of which branch above ran: an existing
# checkout from before --recurse-submodules was added here would
# otherwise stay permanently broken (empty boxes-src/<box_id>/ dirs,
# silently skipped by build_boxes.sh with no error) even after
# updating this script. A no-op if submodules are already populated.
echo "==> Ensuring all box submodules are initialized"
(cd "$ORCHESTRATOR_ROOT" && git submodule update --init --recursive)

# 2. Set up both venvs.
for repo in "$ORCHESTRATOR_ROOT" "$PLATFORM_ROOT"; do
    if [[ ! -d "$repo/.venv" ]]; then
        echo "==> Creating venv in $repo"
        python3 -m venv "$repo/.venv"
    fi
    echo "==> Installing dependencies in $repo"
    "$repo/.venv/bin/pip" install --quiet --upgrade pip
    "$repo/.venv/bin/pip" install --quiet -r "$repo/requirements.txt"
done

# 3. Build every box image (the slow step on first run; fast on reruns
# thanks to Docker's own build cache).
echo "==> Building box images (this can take a few minutes the first time)"
(cd "$ORCHESTRATOR_ROOT" && ./scripts/build_boxes.sh)

# 4. Generate secrets once, reused on every rerun.
if [[ ! -f "$SECRETS_FILE" ]]; then
    echo "==> Generating secrets (saved to $SECRETS_FILE, never commit this)"
    PUBLIC_ADDRESS="$(curl -s --max-time 3 ifconfig.me || true)"
    if [[ -z "$PUBLIC_ADDRESS" ]]; then
        echo "    Could not auto-detect this host's public address -- defaulting to 127.0.0.1."
        echo "    If players will connect from elsewhere, edit PUBLIC_ADDRESS in $SECRETS_FILE and rerun."
        PUBLIC_ADDRESS="127.0.0.1"
    fi
    cat > "$SECRETS_FILE" <<EOF
PUBLIC_ADDRESS=$PUBLIC_ADDRESS
ORCHESTRATOR_AUTH_TOKEN=$(openssl rand -hex 32)
PLATFORM_SESSION_SECRET=$(openssl rand -hex 32)
PLATFORM_ADMIN_USERNAME=admin
PLATFORM_ADMIN_PASSWORD=$(openssl rand -hex 12)

# Uncomment only once a TLS-terminating reverse proxy (e.g. deploy/Caddyfile)
# is already in front of :9200 -- otherwise logins silently stop persisting
# (Secure-flagged cookies are dropped over plain HTTP). See SETUP.md section 4a.
#APP_ENV=production
EOF
fi
# shellcheck disable=SC1090
source "$SECRETS_FILE"
chmod 600 "$SECRETS_FILE"

# 4b. Choose which backend new box instances deploy to. Asked once and
# persisted in $SECRETS_FILE alongside everything else above; skipped
# on reruns unless --backend=... overrides the stored choice. Appends
# rather than regenerating the file so an existing install's admin
# credentials are never disturbed by picking/changing this.
if [[ -z "${ORCHESTRATOR_DEFAULT_BACKEND:-}" || -n "$BACKEND_ARG" ]]; then
    if [[ -n "$BACKEND_ARG" ]]; then
        CHOSEN_BACKEND="$BACKEND_ARG"
    else
        echo
        echo "Which backend should box instances deploy to?"
        echo "  1) Docker      (default -- simplest, works on a single host)"
        echo "  2) Kubernetes  (needs an existing cluster + kubeconfig access)"
        read -r -p "Choice [1]: " backend_choice
        case "${backend_choice:-1}" in
            1|"") CHOSEN_BACKEND="docker" ;;
            2) CHOSEN_BACKEND="kubernetes" ;;
            *) echo "Unrecognized choice '$backend_choice' -- defaulting to Docker." >&2; CHOSEN_BACKEND="docker" ;;
        esac
    fi

    CHOSEN_K8S_CONTEXT=""
    CHOSEN_K8S_POD_CIDR=""
    if [[ "$CHOSEN_BACKEND" == "kubernetes" ]]; then
        if [[ -n "$K8S_CONTEXT_ARG" ]]; then
            CHOSEN_K8S_CONTEXT="$K8S_CONTEXT_ARG"
        else
            CURRENT_CTX="$(kubectl config current-context 2>/dev/null || true)"
            read -r -p "Kubeconfig context${CURRENT_CTX:+ [$CURRENT_CTX]}: " ctx_input
            CHOSEN_K8S_CONTEXT="${ctx_input:-$CURRENT_CTX}"
            if [[ -z "$CHOSEN_K8S_CONTEXT" ]]; then
                echo "No kubeconfig context given and none could be auto-detected -- aborting." >&2
                exit 1
            fi
        fi
        if [[ -n "$K8S_POD_CIDR_ARG" ]]; then
            CHOSEN_K8S_POD_CIDR="$K8S_POD_CIDR_ARG"
        else
            echo "Pod CIDR is cluster-specific and required -- the orchestrator refuses to"
            echo "start the Kubernetes backend without it (see orchestrator/config.py's"
            echo "K8S_POD_CIDR for why). Check your CNI's config if unsure."
            read -r -p "Cluster pod CIDR (e.g. 10.244.0.0/16): " CHOSEN_K8S_POD_CIDR
            if [[ -z "$CHOSEN_K8S_POD_CIDR" ]]; then
                echo "Pod CIDR is required for the Kubernetes backend -- aborting." >&2
                exit 1
            fi
        fi
    fi

    sed -i '/^ORCHESTRATOR_DEFAULT_BACKEND=/d; /^ORCHESTRATOR_K8S_CONTEXT=/d; /^ORCHESTRATOR_K8S_POD_CIDR=/d' "$SECRETS_FILE"
    {
        echo "ORCHESTRATOR_DEFAULT_BACKEND=$CHOSEN_BACKEND"
        [[ -n "$CHOSEN_K8S_CONTEXT" ]] && echo "ORCHESTRATOR_K8S_CONTEXT=$CHOSEN_K8S_CONTEXT"
        [[ -n "$CHOSEN_K8S_POD_CIDR" ]] && echo "ORCHESTRATOR_K8S_POD_CIDR=$CHOSEN_K8S_POD_CIDR"
    } >> "$SECRETS_FILE"
    # shellcheck disable=SC1090
    source "$SECRETS_FILE"
fi
echo "==> Backend: $ORCHESTRATOR_DEFAULT_BACKEND${ORCHESTRATOR_K8S_CONTEXT:+ (kubeconfig context: $ORCHESTRATOR_K8S_CONTEXT)}"

# 4c. Generate deploy.env for each repo, the one piece SETUP.md's move
# to systemd (6c) used to ask you to hand-assemble yourself from
# .quickstart-secrets. Same "generate once, never overwrite" rule as
# $SECRETS_FILE above -- if you've since hand-edited either file (a
# real PUBLIC_ADDRESS, a Kubernetes backend you reconfigured), rerunning
# this script must not clobber it.
if [[ ! -f "$ORCHESTRATOR_ROOT/deploy.env" ]]; then
    echo "==> Generating $ORCHESTRATOR_ROOT/deploy.env"
    {
        echo "ORCHESTRATOR_AUTH_TOKEN=$ORCHESTRATOR_AUTH_TOKEN"
        echo "ORCHESTRATOR_PUBLIC_ADDRESS=$PUBLIC_ADDRESS"
        echo "ORCHESTRATOR_DEFAULT_BACKEND=$ORCHESTRATOR_DEFAULT_BACKEND"
        [[ -n "${ORCHESTRATOR_K8S_CONTEXT:-}" ]] && echo "ORCHESTRATOR_K8S_CONTEXT=$ORCHESTRATOR_K8S_CONTEXT"
        [[ -n "${ORCHESTRATOR_K8S_POD_CIDR:-}" ]] && echo "ORCHESTRATOR_K8S_POD_CIDR=$ORCHESTRATOR_K8S_POD_CIDR"
    } > "$ORCHESTRATOR_ROOT/deploy.env"
    chmod 600 "$ORCHESTRATOR_ROOT/deploy.env"
fi
if [[ ! -f "$PLATFORM_ROOT/deploy.env" ]]; then
    echo "==> Generating $PLATFORM_ROOT/deploy.env"
    cat > "$PLATFORM_ROOT/deploy.env" <<EOF
PLATFORM_ORCHESTRATOR_URL=http://127.0.0.1:9100
PLATFORM_ORCHESTRATOR_AUTH_TOKEN=$ORCHESTRATOR_AUTH_TOKEN
PLATFORM_SESSION_SECRET=$PLATFORM_SESSION_SECRET
# Only used to bootstrap the first Admin row -- a no-op once one
# already exists (see app/main.py:bootstrap_admin), so safe to leave.
PLATFORM_ADMIN_USERNAME=$PLATFORM_ADMIN_USERNAME
PLATFORM_ADMIN_PASSWORD=$PLATFORM_ADMIN_PASSWORD

# Uncomment only once a TLS-terminating reverse proxy (deploy/Caddyfile,
# or \`tailscale serve\` if you're staying Tailscale-only) is already in
# front of :9200 -- otherwise logins silently stop persisting
# (Secure-flagged cookies are dropped over plain HTTP). See SETUP.md 6a.
#APP_ENV=production
EOF
    chmod 600 "$PLATFORM_ROOT/deploy.env"
fi

# Rerun safety: stop any already-running pair first so new uvicorns
# don't die on "address already in use" and the pidfile isn't left
# pointing at dead processes. Best-effort on first run (nothing there).
"$PLATFORM_ROOT/scripts/stop.sh" >/dev/null 2>&1 || true

# 5. Start the orchestrator, then wait for it to answer.
echo "==> Starting ctf-orchestrator on :9100"
(
    cd "$ORCHESTRATOR_ROOT"
    ORCHESTRATOR_PUBLIC_ADDRESS="$PUBLIC_ADDRESS" \
    ORCHESTRATOR_AUTH_TOKEN="$ORCHESTRATOR_AUTH_TOKEN" \
    ORCHESTRATOR_DEFAULT_BACKEND="$ORCHESTRATOR_DEFAULT_BACKEND" \
    ORCHESTRATOR_K8S_CONTEXT="${ORCHESTRATOR_K8S_CONTEXT:-}" \
    ORCHESTRATOR_K8S_POD_CIDR="${ORCHESTRATOR_K8S_POD_CIDR:-}" \
    nohup "$ORCHESTRATOR_ROOT/.venv/bin/uvicorn" orchestrator.main:app --host 127.0.0.1 --port 9100 \
        > "$ORCHESTRATOR_LOG" 2>&1 &
    echo $! > "$PIDS_FILE"
)
for _ in $(seq 1 30); do
    curl -s -o /dev/null http://127.0.0.1:9100/healthz && break
    sleep 1
done
curl -s -o /dev/null http://127.0.0.1:9100/healthz || { echo "orchestrator did not come up -- check $ORCHESTRATOR_LOG"; exit 1; }

# 6. Start ctf-platform, then wait for it to answer.
# APP_ENV defaults to "development" here -- this script's own uvicorn
# process serves plain HTTP directly with no reverse proxy in front of
# it, so "production" (HSTS + a Secure-flagged session cookie) would
# silently break login persistence unless you've put your own
# TLS-terminating proxy (e.g. deploy/Caddyfile) in front of :9200
# yourself. If you have, export APP_ENV=production (or add it to
# .quickstart-secrets, which gets sourced above) before rerunning.
if [[ "${APP_ENV:-development}" == "production" ]]; then
    echo "    APP_ENV=production -- make sure a TLS-terminating reverse proxy is already in front of :9200,"
    echo "    or logins will silently fail to persist (Secure cookies are dropped over plain HTTP)."
fi
echo "==> Starting ctf-platform on :9200"
(
    cd "$PLATFORM_ROOT"
    PLATFORM_ORCHESTRATOR_URL="http://127.0.0.1:9100" \
    PLATFORM_ORCHESTRATOR_AUTH_TOKEN="$ORCHESTRATOR_AUTH_TOKEN" \
    PLATFORM_SESSION_SECRET="$PLATFORM_SESSION_SECRET" \
    PLATFORM_ADMIN_USERNAME="$PLATFORM_ADMIN_USERNAME" \
    PLATFORM_ADMIN_PASSWORD="$PLATFORM_ADMIN_PASSWORD" \
    APP_ENV="${APP_ENV:-development}" \
    nohup "$PLATFORM_ROOT/.venv/bin/uvicorn" app.main:app --host 0.0.0.0 --port 9200 \
        > "$PLATFORM_LOG" 2>&1 &
    echo $! >> "$PIDS_FILE"
)
for _ in $(seq 1 30); do
    curl -s -o /dev/null http://127.0.0.1:9200/ && break
    sleep 1
done
curl -s -o /dev/null http://127.0.0.1:9200/ || { echo "ctf-platform did not come up -- check $PLATFORM_LOG"; exit 1; }

# 7. Seed the Domain Zero Directory / Cloudbreak Pipeline games, and
# fill in The Halcyon Protocol's own missing challenges -- both safe
# to rerun, skip anything that already exists (see each script's own
# docstring). Deliberately non-fatal: under `set -e`, a failure here
# would silently abort the whole script before ever reaching the
# final summary below -- the one place the generated admin password
# gets printed. Seeding is a convenience, not core to "the platform
# is up," so it warns and continues rather than blocking that.
# The fail-closed config (app/config.py) requires PLATFORM_SESSION_SECRET
# in the process environment; `source` above only sets unexported shell
# vars, so seed subprocesses import app.config and crash with RuntimeError
# unless we export here (the uvicorn launches pass their own inline env).
export PLATFORM_SESSION_SECRET PLATFORM_ORCHESTRATOR_AUTH_TOKEN PLATFORM_ADMIN_USERNAME PLATFORM_ADMIN_PASSWORD APP_ENV="${APP_ENV:-development}"
echo "==> Seeding Domain Zero Directory / Cloudbreak Pipeline games"
(cd "$PLATFORM_ROOT" && "$PLATFORM_ROOT/.venv/bin/python3" scripts/seed_new_games.py) \
    || echo "    (warning: seeding failed -- rerun manually with: cd $PLATFORM_ROOT && .venv/bin/python3 scripts/seed_new_games.py)"
echo "==> Seeding Palimpsest Retail / Fathomline / Ironveil Systems games"
(cd "$PLATFORM_ROOT" && "$PLATFORM_ROOT/.venv/bin/python3" scripts/seed_new_games2.py) \
    || echo "    (warning: seeding failed -- rerun manually with: cd $PLATFORM_ROOT && .venv/bin/python3 scripts/seed_new_games2.py)"
echo "==> Seeding Crateline / Farwatch games"
(cd "$PLATFORM_ROOT" && "$PLATFORM_ROOT/.venv/bin/python3" scripts/seed_new_games3.py) \
    || echo "    (warning: seeding failed -- rerun manually with: cd $PLATFORM_ROOT && .venv/bin/python3 scripts/seed_new_games3.py)"
echo "==> Seeding Pocketglass game"
(cd "$PLATFORM_ROOT" && "$PLATFORM_ROOT/.venv/bin/python3" scripts/seed_pocketglass.py) \
    || echo "    (warning: seeding failed -- rerun manually with: cd $PLATFORM_ROOT && .venv/bin/python3 scripts/seed_pocketglass.py)"
echo "==> Seeding Ledgerfall game"
(cd "$PLATFORM_ROOT" && "$PLATFORM_ROOT/.venv/bin/python3" scripts/seed_ledgerfall.py) \
    || echo "    (warning: seeding failed -- rerun manually with: cd $PLATFORM_ROOT && .venv/bin/python3 scripts/seed_ledgerfall.py)"
echo "==> Seeding Ridgeline game"
(cd "$PLATFORM_ROOT" && "$PLATFORM_ROOT/.venv/bin/python3" scripts/seed_ridgeline.py) \
    || echo "    (warning: seeding failed -- rerun manually with: cd $PLATFORM_ROOT && .venv/bin/python3 scripts/seed_ridgeline.py)"
echo "==> Seeding Coreburn game"
(cd "$PLATFORM_ROOT" && "$PLATFORM_ROOT/.venv/bin/python3" scripts/seed_new_games4.py) \
    || echo "    (warning: seeding failed -- rerun manually with: cd $PLATFORM_ROOT && .venv/bin/python3 scripts/seed_new_games4.py)"
echo "==> Filling in The Halcyon Protocol's missing challenges"
(cd "$PLATFORM_ROOT" && "$PLATFORM_ROOT/.venv/bin/python3" scripts/seed_halcyon_gaps.py) \
    || echo "    (warning: seeding failed -- rerun manually with: cd $PLATFORM_ROOT && .venv/bin/python3 scripts/seed_halcyon_gaps.py)"
echo "==> Seeding Bonus Crossovers (the two standalone bonus boxes, in their own game)"
(cd "$PLATFORM_ROOT" && "$PLATFORM_ROOT/.venv/bin/python3" scripts/split_bonus_game.py) \
    || echo "    (warning: seeding failed -- rerun manually with: cd $PLATFORM_ROOT && .venv/bin/python3 scripts/split_bonus_game.py)"
echo "==> Setting grey-box starting-credential descriptions"
(cd "$PLATFORM_ROOT" && "$PLATFORM_ROOT/.venv/bin/python3" scripts/seed_greybox_descriptions.py) \
    || echo "    (warning: seeding failed -- rerun manually with: cd $PLATFORM_ROOT && .venv/bin/python3 scripts/seed_greybox_descriptions.py)"
echo "==> Setting VM-only box descriptions (download/import instructions)"
(cd "$PLATFORM_ROOT" && "$PLATFORM_ROOT/.venv/bin/python3" scripts/seed_vm_only_descriptions.py) \
    || echo "    (warning: seeding failed -- rerun manually with: cd $PLATFORM_ROOT && .venv/bin/python3 scripts/seed_vm_only_descriptions.py)"

# 8. Seed Afterimage game (added by the latest catalog pull; every other
# seed script is wired here but this one was missed -- fresh installs
# otherwise silently get no Afterimage game). Idempotent, DRAFT only.
echo "==> Seeding Afterimage game"
(cd "$PLATFORM_ROOT" && "$PLATFORM_ROOT/.venv/bin/python3" scripts/seed_afterimage.py) \
    || echo "    (warning: seeding failed -- rerun manually with: cd $PLATFORM_ROOT && .venv/bin/python3 scripts/seed_afterimage.py)"

# 9. Start the games that have each individually cleared their own
# full live-exploitation verification sweep (every box genuinely
# exploited, never read off disk) plus this platform's own regression
# suite -- see start_verified_games.py's own docstring. Idempotent,
# so safe on every rerun; a game not yet verified stays untouched in
# DRAFT until it's added to that script's own list.
echo "==> Starting verified games (Crateline, Farwatch, Pocketglass, Ledgerfall, Ridgeline, Coreburn)"
(cd "$PLATFORM_ROOT" && "$PLATFORM_ROOT/.venv/bin/python3" scripts/start_verified_games.py) \
    || echo "    (warning: starting games failed -- rerun manually with: cd $PLATFORM_ROOT && .venv/bin/python3 scripts/start_verified_games.py)"

echo
echo "================================================================"
echo " ctf-platform is up: http://${PUBLIC_ADDRESS}:9200"
echo " Admin login: ${PLATFORM_ADMIN_USERNAME} / ${PLATFORM_ADMIN_PASSWORD}"
echo " (credentials saved in $SECRETS_FILE, reused on every rerun)"
echo " Box backend: ${ORCHESTRATOR_DEFAULT_BACKEND}${ORCHESTRATOR_K8S_CONTEXT:+ (context: $ORCHESTRATOR_K8S_CONTEXT)}"
echo " Stop everything with: ./scripts/stop.sh"
echo " Reset everything (wipe both databases and restart): ./scripts/reset.sh"
echo "================================================================"
