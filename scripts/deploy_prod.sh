#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

ENV_FILE="${ENV_FILE:-.env.production}"
if [[ ! -f "$ENV_FILE" ]]; then
  echo "缺少 $ENV_FILE，请先复制 .env.production.example 并填写密钥。" >&2
  exit 1
fi

docker compose --env-file "$ENV_FILE" -f docker-compose.yml -f docker-compose.prod.yml config >/dev/null
docker compose --env-file "$ENV_FILE" -f docker-compose.yml -f docker-compose.prod.yml up -d --build

echo "等待基础服务健康检查..."
WEB_PORT_VALUE="$(grep -E '^WEB_PORT=' "$ENV_FILE" | cut -d= -f2- | tr -d '[:space:]')"
WEB_PORT_VALUE="${WEB_PORT_VALUE:-8088}"
for _ in $(seq 1 40); do
  if curl -fsS "http://127.0.0.1:${WEB_PORT_VALUE}/rag-api/api/v1/health" >/dev/null 2>&1; then
    echo "API 健康检查通过"
    break
  fi
  sleep 3
done

DOMAIN="$(grep -E '^KB_DOMAIN=' "$ENV_FILE" | cut -d= -f2- | tr -d '[:space:]')"
echo "部署完成：https://${DOMAIN:-kb.owenyuan.dev}/rag-api/api/v1/health"
