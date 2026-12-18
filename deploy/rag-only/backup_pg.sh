#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT_DIR"

ENV_FILE="${ENV_FILE:-.env.prod}"
BACKUP_DIR="${BACKUP_DIR:-$ROOT_DIR/backups}"
RETENTION_DAYS="${RETENTION_DAYS:-14}"
STAMP="$(date +%Y-%m-%d_%H%M%S)"
mkdir -p "$BACKUP_DIR"

POSTGRES_USER="$(grep -E '^POSTGRES_USER=' "$ENV_FILE" | tail -1 | cut -d= -f2- || true)"
POSTGRES_DB="$(grep -E '^POSTGRES_DB=' "$ENV_FILE" | tail -1 | cut -d= -f2- || true)"
POSTGRES_USER="${POSTGRES_USER:-huida}"
POSTGRES_DB="${POSTGRES_DB:-huida}"

docker compose --env-file "$ENV_FILE" -f docker-compose.yml \
  exec -T postgres pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" \
  | gzip > "$BACKUP_DIR/huida-$STAMP.sql.gz"

DATA_DIR="$ROOT_DIR/data"
if [ -d "$DATA_DIR" ] && [ -n "$(find "$DATA_DIR" -mindepth 1 -maxdepth 1 -print -quit)" ]; then
  tar -czf "$BACKUP_DIR/huida-data-$STAMP.tar.gz" -C "$ROOT_DIR" data
  echo "上传目录备份：$BACKUP_DIR/huida-data-$STAMP.tar.gz"
fi

find "$BACKUP_DIR" -name 'huida-*.sql.gz' -mtime "+$RETENTION_DAYS" -delete
find "$BACKUP_DIR" -name 'huida-data-*.tar.gz' -mtime "+$RETENTION_DAYS" -delete
echo "备份完成：$BACKUP_DIR/huida-$STAMP.sql.gz"
