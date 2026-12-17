#!/usr/bin/env bash
# ParadeDB 首次初始化时，用生产环境密码覆盖 agent_biz_schema.sql 里的开发默认值。
set -euo pipefail

if [[ -z "${READONLY_DB_PASSWORD:-}" ]]; then
  echo "READONLY_DB_PASSWORD 未设置，保留开发默认只读密码" >&2
  exit 0
fi

psql -v ON_ERROR_STOP=1 \
  --username "${POSTGRES_USER:-huida}" \
  --dbname "${POSTGRES_DB:-huida}" \
  -c "ALTER ROLE readonly_analyst WITH PASSWORD '${READONLY_DB_PASSWORD}';"
