#!/usr/bin/env bash
# Resets the native (./scripts/quickstart.sh) setup: stops both
# services, wipes both databases, and restarts -- the exact sequence
# SETUP.md's own "Resetting between runs" section describes by hand.
# Not for the Docker Compose path -- use `docker compose down -v`
# followed by ./scripts/start-compose.sh there instead.
set -euo pipefail

PLATFORM_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ORCHESTRATOR_ROOT="$(dirname "$PLATFORM_ROOT")/ctf-orchestrator"

WIPE_SECRETS=0
RESTART=1
ASSUME_YES=0
for arg in "$@"; do
    case "$arg" in
        --wipe-secrets) WIPE_SECRETS=1 ;;
        --no-restart) RESTART=0 ;;
        --yes|-y) ASSUME_YES=1 ;;
        *)
            echo "Unknown option: $arg" >&2
            echo "Usage: $0 [--wipe-secrets] [--no-restart] [--yes]" >&2
            exit 1
            ;;
    esac
done

echo "This will permanently delete:"
echo "  - $PLATFORM_ROOT/platform.db           (all teams, games, challenges, solves)"
echo "  - $ORCHESTRATOR_ROOT/orchestrator.db    (all instance records)"
if [[ "$WIPE_SECRETS" -eq 1 ]]; then
    echo "  - $PLATFORM_ROOT/.quickstart-secrets    (admin password, public address, both secrets -- all regenerated fresh)"
fi
echo "Box images and any already-running box containers are left untouched."
echo

if [[ "$ASSUME_YES" -ne 1 ]]; then
    read -r -p "Type 'yes' to continue: " confirm
    if [[ "$confirm" != "yes" ]]; then
        echo "Aborted -- nothing was deleted."
        exit 1
    fi
fi

echo "==> Stopping services"
"$PLATFORM_ROOT/scripts/stop.sh"

echo "==> Wiping databases"
rm -f "$PLATFORM_ROOT/platform.db" "$ORCHESTRATOR_ROOT/orchestrator.db"

if [[ "$WIPE_SECRETS" -eq 1 ]]; then
    echo "==> Wiping .quickstart-secrets (fresh admin credentials on next start)"
    rm -f "$PLATFORM_ROOT/.quickstart-secrets"
fi

if [[ "$RESTART" -eq 1 ]]; then
    echo "==> Restarting"
    "$PLATFORM_ROOT/scripts/quickstart.sh"
else
    echo "==> Done. Start it back up when you're ready with: ./scripts/quickstart.sh"
fi
