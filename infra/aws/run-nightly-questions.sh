#!/usr/bin/env bash
set -euo pipefail

# Cost-controlled nightly OpenRouter question factory (03:00 AM IST / 21:30 UTC).
# Strictly zero retries (MAX_VERIFY_RETRIES=0), max 5 gaps x 2 questions = 10 Qs/night.
APP_DIR="/opt/maths-ai"
if [[ -f "${APP_DIR}/.env.prod" ]]; then
  set -a
  source "${APP_DIR}/.env.prod"
  set +a
fi

PG_IP="$(docker inspect -f '{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}' mathsai-postgres)"
if [[ -z "${PG_IP}" ]]; then
  echo "[$(date -u)] ERROR: mathsai-postgres container IP not found"
  exit 1
fi

cd "${APP_DIR}/3-ai-content-factory"
echo "[$(date -u)] Starting nightly OpenRouter question batch (0 retries, max 5x2=10 Qs)..."

LLM_PROVIDER=openrouter \
EMBEDDING_PROVIDER=openrouter \
OPENROUTER_MODEL="${OPENROUTER_MODEL:-qwen/qwen3-235b-a22b-2507}" \
OPENROUTER_EMBEDDING_MODEL="${OPENROUTER_EMBEDDING_MODEL:-openai/text-embedding-3-small}" \
OPENROUTER_SECRET_NAME="${OPENROUTER_SECRET_NAME:-mathsai/openrouter-api-key}" \
MAX_VERIFY_RETRIES=0 \
USE_DOCKER_SANDBOX=true \
SYMPY_DOCKER_IMAGE=mathsai-sympy-sandbox:latest \
AWS_REGION="${AWS_REGION:-ap-south-1}" \
DATABASE_URL="postgresql://${POSTGRES_USER}:${POSTGRES_PASSWORD}@${PG_IP}:5432/${POSTGRES_DB}" \
.venv/bin/python -m jobs.run_factory --job questions --max-gaps 5 --max-per-gap 2

docker compose --env-file "${APP_DIR}/.env.prod" -f "${APP_DIR}/docker-compose.prod.yml" restart api
echo "[$(date -u)] Nightly question batch complete and API reloaded."
