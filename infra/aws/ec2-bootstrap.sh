#!/usr/bin/env bash
set -euo pipefail

# EC2 Ubuntu 24.04 ARM64 bootstrap script for MathsAI (idempotent).
# Expects env vars injected by User Data wrapper: REPO_URL, AWS_REGION, S3_VIDEO_BUCKET, CDN_BASE_URL.

REPO_URL="${REPO_URL:-https://github.com/rajbatti/maths-ai.git}"
APP_DIR="/opt/maths-ai"
AWS_REGION="${AWS_REGION:-ap-south-1}"
S3_VIDEO_BUCKET="${S3_VIDEO_BUCKET:-}"
CDN_BASE_URL="${CDN_BASE_URL:-}"

export DEBIAN_FRONTEND=noninteractive
apt-get update -y
apt-get install -y --no-install-recommends git curl ca-certificates openssl unzip cron

# 1. Add 2 GB swap so Postgres + Docker builds run smoothly on t4g.small (2 GB RAM)
if ! swapon --show | grep -q '/swapfile'; then
  fallocate -l 2G /swapfile
  chmod 600 /swapfile
  mkswap /swapfile
  swapon /swapfile
  echo '/swapfile none swap sw 0 0' >> /etc/fstab
fi

# 2. Install Docker Engine + Compose plugin
if ! command -v docker >/dev/null 2>&1; then
  curl -fsSL https://get.docker.com | sh
  systemctl enable --now docker
  usermod -aG docker ubuntu || true
fi

# 3. Install AWS CLI v2 (ARM64) for S3 backups & SSM access
if ! command -v aws >/dev/null 2>&1; then
  curl -fsSL "https://awscli.amazonaws.com/awscli-exe-linux-aarch64.zip" -o /tmp/awscliv2.zip
  unzip -q /tmp/awscliv2.zip -d /tmp
  /tmp/aws/install
  rm -rf /tmp/aws /tmp/awscliv2.zip
fi

# 4. Fetch repository directly from GitHub
if [[ ! -d "${APP_DIR}/.git" ]]; then
  git clone --branch main "${REPO_URL}" "${APP_DIR}"
else
  cd "${APP_DIR}" && git fetch origin main && git reset --hard origin/main
fi

# 5. Create .env.prod once with strong random Postgres password
if [[ ! -f "${APP_DIR}/.env.prod" ]]; then
  PG_PASS="$(openssl rand -hex 20)"
  cat > "${APP_DIR}/.env.prod" <<EOF
POSTGRES_USER=mathsai
POSTGRES_PASSWORD=${PG_PASS}
POSTGRES_DB=mathsai
DEV_IN_MEMORY=false
CORS_ORIGINS=*
AWS_REGION=${AWS_REGION}
S3_VIDEO_BUCKET=${S3_VIDEO_BUCKET}
CDN_BASE_URL=${CDN_BASE_URL}
EOF
  chmod 600 "${APP_DIR}/.env.prod"
fi

# 6. Install scripts & IST cron schedule (UTC = IST - 5h30m)
chmod +x "${APP_DIR}/infra/aws/s3-backup.sh" "${APP_DIR}/infra/aws/redeploy.sh" "${APP_DIR}/infra/aws/run-nightly-questions.sh"
ln -sf "${APP_DIR}/infra/aws/redeploy.sh" /usr/local/bin/mathsai-deploy

cat > /etc/cron.d/mathsai <<EOF
SHELL=/bin/bash
PATH=/usr/local/sbin:/usr/local/bin:/sbin:/bin:/usr/sbin:/usr/bin
# 02:00 AM IST (20:30 UTC) — Analytics Loop 2 (Cohort learning)
30 20 * * * root cd ${APP_DIR}/4-analytics-engine && /usr/bin/python3 -m jobs.run_analytics --job loop2 >> /var/log/mathsai-analytics.log 2>&1
# 03:00 AM IST (21:30 UTC) — Live AI Question Factory (OpenRouter Qwen3 235B + SymPy sandbox, 0 retries, max 10 Qs/night)
30 21 * * * root ${APP_DIR}/infra/aws/run-nightly-questions.sh >> /var/log/mathsai-factory.log 2>&1
# 03:30 AM IST (22:00 UTC) — AI Video Factory (dry-run until Manim/FFmpeg worker enabled)
00 22 * * * root cd ${APP_DIR}/3-ai-content-factory && /usr/bin/python3 -m jobs.run_factory --job videos --dry-run >> /var/log/mathsai-factory.log 2>&1
# 05:00 AM IST (23:30 UTC) — Analytics Loop 1 (Daily Mix feed pre-compute)
30 23 * * * root cd ${APP_DIR}/4-analytics-engine && /usr/bin/python3 -m jobs.run_analytics --job loop1 >> /var/log/mathsai-analytics.log 2>&1
# 04:00 AM IST (22:30 UTC) — Daily Postgres backup to S3
30 22 * * * root ${APP_DIR}/infra/aws/s3-backup.sh >> /var/log/mathsai-backup.log 2>&1
EOF
chmod 644 /etc/cron.d/mathsai
systemctl restart cron || true

# 7. Launch production stack & seed PostgreSQL idempotently
cd "${APP_DIR}"
docker compose --env-file .env.prod -f docker-compose.prod.yml up -d --build
docker exec mathsai-api python3 db/seed_db.py || true
