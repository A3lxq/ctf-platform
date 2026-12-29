#!/usr/bin/env bash
# Docker-based one-command setup: generates .env with random secrets on
# first run (reused on every rerun), then `docker compose up`. See
# ./scripts/quickstart.sh for the native alternative, and SETUP.md for
# the trade-offs between the two -- most notably that this grants the
# orchestrator container the real host's /var/run/docker.sock.
set -euo pipefail

PLATFORM_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENV_FILE="$PLATFORM_ROOT/.env"

cd "$PLATFORM_ROOT"

if [[ ! -f "$ENV_FILE" ]]; then
    echo "==> Generating $ENV_FILE (never commit this)"
    PUBLIC_ADDRESS="$(curl -s --max-time 3 ifconfig.me || true)"
    if [[ -z "$PUBLIC_ADDRESS" ]]; then
        echo "    Could not auto-detect this host's public address -- defaulting to 127.0.0.1."
        echo "    If players will connect from elsewhere, edit PUBLIC_ADDRESS in $ENV_FILE and rerun."
        PUBLIC_ADDRESS="127.0.0.1"
    fi
    (
        umask 077
        cat > "$ENV_FILE" <<EOF
PUBLIC_ADDRESS=$PUBLIC_ADDRESS
ORCHESTRATOR_AUTH_TOKEN=$(openssl rand -hex 32)
ADMIN_USERNAME=admin
ADMIN_PASSWORD=$(openssl rand -hex 12)
SESSION_SECRET=$(openssl rand -hex 32)
ORCHESTRATOR_MAX_INSTANCES_PER_TEAM=4

# Uncomment only once a TLS-terminating reverse proxy (e.g. deploy/Caddyfile)
# is already in front of :9200 -- otherwise logins silently stop persisting
# (Secure-flagged cookies are dropped over plain HTTP). See SETUP.md section 6a.
#APP_ENV=production
EOF
    )
    chmod 600 "$ENV_FILE"
else
    echo "==> Found existing $ENV_FILE, reusing it"
fi

# shellcheck disable=SC1090
source "$ENV_FILE"

echo "==> docker compose up -d --build (first run builds everything, including every box image -- can take a while)"
docker compose up -d --build

echo "==> Waiting for ctf-platform to answer on :9200"
for _ in $(seq 1 60); do
    curl -s -o /dev/null http://127.0.0.1:9200/ && break
    sleep 2
done
curl -s -o /dev/null http://127.0.0.1:9200/ || { echo "ctf-platform did not come up -- check: docker compose logs"; exit 1; }

echo "==> Seeding Domain Zero Directory / Cloudbreak Pipeline games"
docker compose exec -T platform python3 scripts/seed_new_games.py
echo "==> Seeding Palimpsest Retail / Fathomline / Ironveil Systems games"
docker compose exec -T platform python3 scripts/seed_new_games2.py
echo "==> Seeding Crateline / Farwatch games (checkpoint -- only their built boxes so far)"
docker compose exec -T platform python3 scripts/seed_new_games3.py
echo "==> Filling in The Halcyon Protocol's missing challenges"
docker compose exec -T platform python3 scripts/seed_halcyon_gaps.py
echo "==> Seeding Bonus Crossovers (the two standalone bonus boxes, in their own game)"
docker compose exec -T platform python3 scripts/split_bonus_game.py
echo "==> Setting grey-box starting-credential descriptions"
docker compose exec -T platform python3 scripts/seed_greybox_descriptions.py
echo "==> Setting VM-only box descriptions (download/import instructions)"
docker compose exec -T platform python3 scripts/seed_vm_only_descriptions.py
echo "==> Seeding Afterimage game"
docker compose exec -T platform python3 scripts/seed_afterimage.py

echo
echo "================================================================"
echo " ctf-platform is up: http://${PUBLIC_ADDRESS}:9200"
echo " Admin login: ${ADMIN_USERNAME} / ${ADMIN_PASSWORD}"
echo " (credentials saved in $ENV_FILE, reused on every rerun)"
echo " Stop everything with: docker compose down"
echo "================================================================"
