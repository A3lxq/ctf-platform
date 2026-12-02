#!/usr/bin/env bash
# Stops both services started by ./scripts/quickstart.sh.
set -uo pipefail

PLATFORM_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PIDS_FILE="$PLATFORM_ROOT/.quickstart.pids"
PORTS=(9100 9200)

if [[ -f "$PIDS_FILE" ]]; then
    while read -r pid; do
        [[ -n "$pid" ]] || continue
        if kill -0 "$pid" 2>/dev/null; then
            echo "==> Stopping PID $pid (from $PIDS_FILE)"
            kill "$pid"
        else
            echo "==> PID $pid (from $PIDS_FILE) already gone"
        fi
    done < "$PIDS_FILE"
    rm -f "$PIDS_FILE"
else
    echo "No $PIDS_FILE found -- nothing recorded by quickstart.sh to stop."
fi

# The pidfile above is only as good as quickstart.sh's own last write --
# it goes stale, and this is the only thing that actually stops
# anything, whenever the real server is running under a DIFFERENT pid
# than whatever's currently recorded there (a crashed/orphaned prior
# quickstart.sh run is the common case). Confirmed to happen in
# practice, not theoretical: a stale .quickstart.pids left this script
# killing nothing while the real server kept running and kept serving
# already-"reset" data from its own still-open, since-deleted database
# file handle. So always also check what's ACTUALLY bound to this
# project's own fixed ports and stop that directly too -- restricted to
# a process literally named uvicorn (this project's own server) so an
# unrelated service that happens to be using one of these ports is
# never touched.
for port in "${PORTS[@]}"; do
    line=$(ss -ltnp 2>/dev/null | grep -P ":${port}\s" || true)
    [[ -n "$line" ]] || continue
    pid=$(grep -oP 'pid=\K[0-9]+' <<< "$line")
    name=$(grep -oP '\(\("\K[a-zA-Z0-9_.-]+' <<< "$line")
    [[ "$name" == "uvicorn" && -n "$pid" ]] || continue
    if kill -0 "$pid" 2>/dev/null; then
        echo "==> Stopping PID $pid (uvicorn still bound to port $port, not caught by $PIDS_FILE)"
        kill "$pid"
    fi
done

sleep 1
still_up=0
for port in "${PORTS[@]}"; do
    if ss -ltn 2>/dev/null | grep -q -P ":${port}\s"; then
        echo "WARNING: port $port is still bound after stop.sh -- something didn't die. Check 'ss -ltnp | grep $port' by hand." >&2
        still_up=1
    fi
done
[[ "$still_up" -eq 0 ]] && echo "==> Stopped. Box containers themselves are untouched -- they expire/reap on their own normal TTL."
exit 0
