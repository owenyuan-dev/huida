#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

ENV_FILE="${ENV_FILE:-.env.production}"
BACKUP_DIR="${BACKUP_DIR:-$ROOT_DIR/backups}"
RETENTION_DAYS="${RETENTION_DAYS:-14}"
STAMP="$(date +%Y-%m-%d_%H%M%S)"
mkdir -p "$BACKUP_DIR"

set -a
# shellcheck disable=SC1090
source "$ENV_FILE"
set +a

docker compose --env-file "$ENV_FILE" -f docker-compose.yml -f docker-compose.prod.yml \
  exec -T paradedb pg_dump -U "${POSTGRES_USER:-huida}" -d "${POSTGRES_DB:-huida}" \
  | gzip > "$BACKUP_DIR/huida-$STAMP.sql.gz"

find "$BACKUP_DIR" -name 'huida-*.sql.gz' -mtime "+$RETENTION_DAYS" -delete
echo "备份完成：$BACKUP_DIR/huida-$STAMP.sql.gz"
