#!/usr/bin/env bash
# Weekly disk hygiene for the host's shared Docker daemon (PLAN P2.5).
#
# NEVER `docker image prune -a` here (or anywhere on this host) -- it
# deletes every image not currently backing a running container, i.e.
# every box image, period, between CTF events when nothing is running.
# Dangling (untagged, unreferenced) images and build cache older than a
# week are always safe to drop; neither can ever be a box's own tagged
# image.
set -euo pipefail

docker image prune -f
docker builder prune -f --filter "until=168h"
