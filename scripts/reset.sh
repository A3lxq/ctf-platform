#!/usr/bin/env bash
# Resets the native (./scripts/quickstart.sh) setup: stops both
# services, wipes both databases, and restarts -- the exact sequence
# SETUP.md's own "Resetting between runs" section describes by hand.
# Not for the Docker Compose path -- use `docker compose down -v`
# followed by ./scripts/start-compose.sh there instead.
#
# Optionally also does a full Docker-side wipe (every box container,
# every orchestrator-created box network, every ctf-boxes/* image, and
# the build cache) -- asked about interactively unless --wipe-docker
# or --no-wipe-docker is passed, for a clean fresh install.
#
# --rebuild-boxes is a narrower, targeted alternative to --wipe-docker:
# after pulling a fix that landed in a box's own repo (a submodule
# bump, or a re-sync of a vendored non-submodule copy under
# ctf-orchestrator/boxes-src/ -- see that dir's own boxes for which is
# which), the box's already-built image is still the old, unfixed one
# until it's explicitly removed and rebuilt. This does exactly that for
# just the box_ids given, leaving every other box's container/image
# untouched -- unlike --wipe-docker, which tears down every team's
# running instance across every box.
set -euo pipefail

PLATFORM_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ORCHESTRATOR_ROOT="$(dirname "$PLATFORM_ROOT")/ctf-orchestrator"

WIPE_SECRETS=0
RESTART=1
ASSUME_YES=0
WIPE_DOCKER=""   # "" = ask interactively, 1 = yes, 0 = no
REBUILD_BOXES=()
for arg in "$@"; do
    case "$arg" in
        --wipe-secrets) WIPE_SECRETS=1 ;;
        --no-restart) RESTART=0 ;;
        --yes|-y) ASSUME_YES=1 ;;
        --wipe-docker) WIPE_DOCKER=1 ;;
        --no-wipe-docker) WIPE_DOCKER=0 ;;
        --rebuild-boxes=*) IFS=',' read -ra _new_boxes <<< "${arg#--rebuild-boxes=}"; REBUILD_BOXES+=("${_new_boxes[@]}") ;;
        *)
            echo "Unknown option: $arg" >&2
            echo "Usage: $0 [--wipe-secrets] [--no-restart] [--yes] [--wipe-docker|--no-wipe-docker] [--rebuild-boxes=<box_id>[,<box_id>...]]" >&2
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
echo "Box images and any already-running box containers are left untouched,"
echo "unless you opt into the Docker wipe below."
echo

if [[ "$ASSUME_YES" -ne 1 ]]; then
    read -r -p "Type 'yes' to continue: " confirm
    if [[ "$confirm" != "yes" ]]; then
        echo "Aborted -- nothing was deleted."
        exit 1
    fi
fi

if [[ -z "$WIPE_DOCKER" ]]; then
    echo
    echo "Separately: every team's box containers/networks, every built box"
    echo "image, and the Docker build cache are normally left alone by this"
    echo "script -- they're only worth clearing for a full fresh wipe/"
    echo "reinstall (e.g. retiring one event's boxes before a new one),"
    echo "since it stops and removes EVERY team's running instance, not"
    echo "just this platform's own state."
    read -r -p "Also remove all box containers/networks/images and prune the Docker build cache? [y/N]: " wipe_docker_confirm
    case "$wipe_docker_confirm" in
        y|Y|yes|YES) WIPE_DOCKER=1 ;;
        *) WIPE_DOCKER=0 ;;
    esac
fi

echo "==> Stopping services"
"$PLATFORM_ROOT/scripts/stop.sh"

echo "==> Wiping databases"
rm -f "$PLATFORM_ROOT/platform.db" "$ORCHESTRATOR_ROOT/orchestrator.db"

if [[ "$WIPE_SECRETS" -eq 1 ]]; then
    echo "==> Wiping .quickstart-secrets (fresh admin credentials on next start)"
    rm -f "$PLATFORM_ROOT/.quickstart-secrets"
fi

if [[ "$WIPE_DOCKER" -eq 1 ]]; then
    echo "==> Removing lingering box containers (ctf-<box>-<team>[-...])"
    mapfile -t ctf_containers < <(docker ps -a --format '{{.Names}}' | grep -E '^ctf-' || true)
    if [[ "${#ctf_containers[@]}" -gt 0 ]]; then
        docker rm -f "${ctf_containers[@]}" >/dev/null
        echo "    removed ${#ctf_containers[@]} container(s)"
    else
        echo "    none found"
    fi

    echo "==> Removing orchestrator-created box networks"
    mapfile -t ctf_networks < <(docker network ls --format '{{.Name}}' | grep -E '^ctf-' || true)
    if [[ "${#ctf_networks[@]}" -gt 0 ]]; then
        docker network rm "${ctf_networks[@]}" >/dev/null 2>&1 || true
        echo "    removed ${#ctf_networks[@]} network(s)"
    else
        echo "    none found"
    fi

    echo "==> Removing box images (ctf-boxes/*)"
    mapfile -t ctf_images < <(docker images --format '{{.Repository}}:{{.Tag}}' | grep -E '^ctf-boxes/' || true)
    if [[ "${#ctf_images[@]}" -gt 0 ]]; then
        docker rmi -f "${ctf_images[@]}" >/dev/null
        echo "    removed ${#ctf_images[@]} image(s)"
    else
        echo "    none found"
    fi

    echo "==> Pruning the Docker build cache"
    docker builder prune -af
fi

if ((${#REBUILD_BOXES[@]} > 0)); then
    echo "==> Updating submodules for: ${REBUILD_BOXES[*]}"
    for box_id in "${REBUILD_BOXES[@]}"; do
        if git -C "$ORCHESTRATOR_ROOT" config -f "$ORCHESTRATOR_ROOT/.gitmodules" --get "submodule.boxes-src/${box_id}.path" >/dev/null 2>&1; then
            git -C "$ORCHESTRATOR_ROOT" submodule update --remote --checkout -- "boxes-src/${box_id}"
        else
            echo "    ${box_id} is not a submodule -- if it's one of the hand-vendored"
            echo "    boxes under boxes-src/ (no .gitmodules entry, e.g. a Halcyon or"
            echo "    bonus box adapted for DockerBackend), re-sync it from its own"
            echo "    source repo first; this script only advances submodule pointers."
        fi
    done

    echo "==> Removing stale images for: ${REBUILD_BOXES[*]}"
    for box_id in "${REBUILD_BOXES[@]}"; do
        mapfile -t stale_images < <(docker images --format '{{.Repository}}:{{.Tag}}' | grep -E "^ctf-boxes/${box_id}(-[a-z0-9-]+)?:latest$" || true)
        if ((${#stale_images[@]} > 0)); then
            docker rmi -f "${stale_images[@]}" >/dev/null
            echo "    removed: ${stale_images[*]}"
        else
            echo "    ${box_id}: no existing image found (first build)"
        fi
    done

    echo "==> Rebuilding: ${REBUILD_BOXES[*]}"
    "$ORCHESTRATOR_ROOT/scripts/build_boxes.sh" "${REBUILD_BOXES[@]}"
fi

if [[ "$RESTART" -eq 1 ]]; then
    echo "==> Restarting"
    "$PLATFORM_ROOT/scripts/quickstart.sh"
else
    echo "==> Done. Start it back up when you're ready with: ./scripts/quickstart.sh"
fi
