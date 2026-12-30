#!/usr/bin/env bash
# Isolated throwaway stack for both repos' test suites -- separate
# ports, databases, box-container-name prefix, and Docker port pool
# from whatever real quickstart.sh/production pair is already running,
# so the two can coexist on one host without interfering.
#
# Plan: PLAN-fix-limitations-and-24x7.md P0.1. Hazard this exists for:
# container_sweep.py force-removes any Docker container whose name
# starts with config.CONTAINER_NAME_PREFIX and isn't a live instance's
# own container_ref. Two orchestrators sharing one Docker daemon with
# the SAME prefix would delete each other's boxes -- this stack uses
# "tst-" instead of the real deployment's default "ctf-" specifically
# to avoid that.
#
# Usage:
#   ./scripts/test-stack.sh start   # default if no argument given
#   ./scripts/test-stack.sh stop
#
# Env vars to point a test run at the stack this starts:
#   PLATFORM_TEST_URL=http://127.0.0.1:9250
#   ORCHESTRATOR_TEST_URL=http://127.0.0.1:9150
#   PLATFORM_ADMIN_USERNAME=admin  PLATFORM_ADMIN_PASSWORD=testpass123
# (testpass123 matches every test file's own hardcoded default, so
# nothing extra needs exporting for the admin login fixtures to work.)
set -euo pipefail

PLATFORM_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ORCHESTRATOR_ROOT="$(dirname "$PLATFORM_ROOT")/ctf-orchestrator"
STACK_DIR="$PLATFORM_ROOT/.test-stack"
PIDS_FILE="$PLATFORM_ROOT/.test-stack.pids"
ORCHESTRATOR_LOG="$STACK_DIR/orchestrator.log"
PLATFORM_LOG="$STACK_DIR/platform.log"

ORCH_PORT=9150
PLATFORM_PORT=9250
CONTAINER_PREFIX="tst-"
# Disjoint from the real deployment's 20000-29999 AND from
# K8S_NODE_PORT_POOL_START/END's own default (30000-32767) -- a test run
# against the Kubernetes backend would otherwise collide with real
# NodePort allocations too.
BOX_PORT_POOL_START=40000
BOX_PORT_POOL_END=40999

ACTION="${1:-start}"

stop_stack() {
    if [[ -f "$PIDS_FILE" ]]; then
        while read -r pid; do
            [[ -n "$pid" ]] || continue
            if kill -0 "$pid" 2>/dev/null; then
                echo "==> Stopping PID $pid (from $PIDS_FILE)"
                kill "$pid"
            fi
        done < "$PIDS_FILE"
        rm -f "$PIDS_FILE"
    fi
    # Same stale-pidfile defense as scripts/stop.sh: also catch a uvicorn
    # still bound to this stack's own fixed ports under a different PID.
    for port in "$ORCH_PORT" "$PLATFORM_PORT"; do
        line=$(ss -ltnp 2>/dev/null | grep -P ":${port}\s" || true)
        [[ -n "$line" ]] || continue
        pid=$(grep -oP 'pid=\K[0-9]+' <<< "$line")
        name=$(grep -oP '\(\("\K[a-zA-Z0-9_.-]+' <<< "$line")
        [[ "$name" == "uvicorn" && -n "$pid" ]] || continue
        echo "==> Stopping PID $pid (uvicorn still bound to port $port)"
        kill "$pid" 2>/dev/null || true
    done
    sleep 1
    echo "==> Test stack stopped. Box containers prefixed '$CONTAINER_PREFIX' are left for the orchestrator's own reaper/sweep to clean up (they're on a short TTL already)."
}

if [[ "$ACTION" == "stop" ]]; then
    stop_stack
    exit 0
elif [[ "$ACTION" != "start" ]]; then
    echo "Usage: $0 [start|stop]" >&2
    exit 1
fi

if [[ ! -d "$ORCHESTRATOR_ROOT" ]]; then
    echo "ctf-orchestrator not found at $ORCHESTRATOR_ROOT -- run ./scripts/quickstart.sh once first (it clones it as a sibling)." >&2
    exit 1
fi
for repo in "$ORCHESTRATOR_ROOT" "$PLATFORM_ROOT"; do
    if [[ ! -x "$repo/.venv/bin/uvicorn" ]]; then
        echo "No venv at $repo/.venv -- run ./scripts/quickstart.sh once first to set it up." >&2
        exit 1
    fi
done

# Always start from a clean slate -- "temporary" means disposable, not
# persisted across runs. Stop any stack already running on these exact
# ports/pidfile first so a stale one isn't left orphaned alongside a new one.
stop_stack >/dev/null 2>&1 || true
rm -rf "$STACK_DIR"
mkdir -p "$STACK_DIR"

SESSION_SECRET="$(openssl rand -hex 32)"

# No ORCHESTRATOR_AUTH_TOKEN here -- APP_ENV=development explicitly puts
# the orchestrator in its own documented no-auth mode (config.py: "None
# disables auth check (development only)"). Every one of ctf-orchestrator's
# own existing box tests (phase2-26) predates the bearer-token requirement
# and sends no Authorization header at all; generating a real token here
# would 401 all of them instead of actually running them.
echo "==> Starting test ctf-orchestrator on :$ORCH_PORT (prefix '$CONTAINER_PREFIX', box ports $BOX_PORT_POOL_START-$BOX_PORT_POOL_END, no-auth dev mode)"
(
    cd "$ORCHESTRATOR_ROOT"
    ORCHESTRATOR_DATABASE_URL="sqlite:///$STACK_DIR/orchestrator.db" \
    APP_ENV=development \
    ORCHESTRATOR_CONTAINER_PREFIX="$CONTAINER_PREFIX" \
    ORCHESTRATOR_PORT_POOL_START="$BOX_PORT_POOL_START" \
    ORCHESTRATOR_PORT_POOL_END="$BOX_PORT_POOL_END" \
    nohup "$ORCHESTRATOR_ROOT/.venv/bin/uvicorn" orchestrator.main:app --host 127.0.0.1 --port "$ORCH_PORT" \
        > "$ORCHESTRATOR_LOG" 2>&1 &
    echo $! > "$PIDS_FILE"
)
for _ in $(seq 1 30); do
    curl -s -o /dev/null "http://127.0.0.1:$ORCH_PORT/healthz" && break
    sleep 1
done
curl -s -o /dev/null "http://127.0.0.1:$ORCH_PORT/healthz" || { echo "test orchestrator did not come up -- check $ORCHESTRATOR_LOG"; exit 1; }

echo "==> Starting test ctf-platform on :$PLATFORM_PORT (rate limits raised)"
(
    cd "$PLATFORM_ROOT"
    PLATFORM_DATABASE_URL="sqlite:///$STACK_DIR/platform.db" \
    PLATFORM_ORCHESTRATOR_URL="http://127.0.0.1:$ORCH_PORT" \
    PLATFORM_SESSION_SECRET="$SESSION_SECRET" \
    PLATFORM_ADMIN_USERNAME="admin" \
    PLATFORM_ADMIN_PASSWORD="testpass123" \
    PLATFORM_REGISTER_RATE_LIMIT_MAX_ATTEMPTS=100000 \
    PLATFORM_LOGIN_RATE_LIMIT_MAX_ATTEMPTS=100000 \
    APP_ENV=development \
    nohup "$PLATFORM_ROOT/.venv/bin/uvicorn" app.main:app --host 127.0.0.1 --port "$PLATFORM_PORT" \
        > "$PLATFORM_LOG" 2>&1 &
    echo $! >> "$PIDS_FILE"
)
for _ in $(seq 1 30); do
    curl -s -o /dev/null "http://127.0.0.1:$PLATFORM_PORT/" && break
    sleep 1
done
curl -s -o /dev/null "http://127.0.0.1:$PLATFORM_PORT/" || { echo "test platform did not come up -- check $PLATFORM_LOG"; exit 1; }

echo
echo "================================================================"
echo " Test stack is up."
echo "   PLATFORM_TEST_URL=http://127.0.0.1:$PLATFORM_PORT"
echo "   ORCHESTRATOR_TEST_URL=http://127.0.0.1:$ORCH_PORT"
echo "   admin / testpass123"
echo " Logs: $ORCHESTRATOR_LOG , $PLATFORM_LOG"
echo " Stop with: ./scripts/test-stack.sh stop"
echo "================================================================"
