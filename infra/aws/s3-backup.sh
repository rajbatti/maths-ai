#!/usr/bin/env bash
set -euo pipefail

# Daily compressed Postgres backup to S3 (runs from cron on EC2)
APP_DIR="/opt/maths-ai"
if [[ -f "${APP_DIR}/.env.prod" ]]; then
  set -a
  source "${APP_DIR}/.env.prod"
  set +a
fi

if [[ -z "${S3_VIDEO_BUCKET:-}" ]]; then
  echo "S3_VIDEO_BUCKET not set; skipping backup"
  exit 0
fi

TS="$(date -u +%Y%m%dT%H%M%SZ)"
OUT="/tmp/mathsai_${TS}.sql.gz"
docker exec mathsai-postgres pg_dump -U "${POSTGRES_USER:-mathsai}" "${POSTGRES_DB:-mathsai}" | gzip > "${OUT}"
aws s3 cp "${OUT}" "s3://${S3_VIDEO_BUCKET}/backups/postgres/mathsai_${TS}.sql.gz" --region "${AWS_REGION:-ap-south-1}"
rm -f "${OUT}"
echo "[$(date -u)] Backed up database to s3://${S3_VIDEO_BUCKET}/backups/postgres/mathsai_${TS}.sql.gz"
