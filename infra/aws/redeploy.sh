#!/usr/bin/env bash
set -euo pipefail

# One-command EC2 redeploy helper: pulls latest code from GitHub and rebuilds containers
APP_DIR="/opt/maths-ai"
cd "${APP_DIR}"
git fetch origin main
git reset --hard origin/main
docker compose --env-file .env.prod -f docker-compose.prod.yml up -d --build
docker exec mathsai-api python3 db/seed_db.py
docker compose --env-file .env.prod -f docker-compose.prod.yml restart api
docker image prune -f
curl -sf http://127.0.0.1/health && echo ""
echo "[$(date -u)] Redeploy completed cleanly."
