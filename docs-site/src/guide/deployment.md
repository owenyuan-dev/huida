# Private Container Deployment Guide

## 1. One-command dual-backend topology

`docker-compose.yml` orchestrates six core containers:
- `paradedb` (PostgreSQL 18 + pgvector + ParadeDB BM25; loads `schema.sql` and `agent_biz_schema.sql`)
- `redis` (Redis 7 for Java Reactive Lua token-bucket limiting)
- `gateway` (Spring Boot 4.0 WebFlux non-root image, `:8090`)
- `api` (Python 3.12 multi-stage non-root image, `:8000`)
- `mcp` (FastMCP business bridge, `:8020`)
- `web` (Nginx + Vue 3, `:8088`, with zero-buffer SSE proxies for `/gateway-api/` and `/rag-api/`)

```bash
cp .env.example .env
# Replace production secrets: GATEWAY_JWT_SECRET, INTERNAL_API_TOKEN, ADMIN_API_KEY
# Set APP_ENV=production (admin APIs fail closed when keys are missing)
docker compose up -d --build
```

> For admin calls from the browser, run
> `localStorage.setItem('huida_admin_key', '<ADMIN_API_KEY>')` in the console
> (or use the CLI `HUIDA_ADMIN_API_KEY` environment variable).
> In production, missing `ADMIN_API_KEY` returns 503 instead of silently allowing access.

## 2. Nginx zero-buffer SSE proxy

`web/nginx.conf` forces the following for `/gateway-api/` and `/rag-api/`:
- `proxy_http_version 1.1;`
- `proxy_set_header Connection "";`
- `proxy_buffering off;`
- `proxy_cache off;`
- `gzip off;`
- `proxy_read_timeout 300s;`

This keeps LLM tokens and HITL events streaming to the browser without buffering.

## 3. Air-gapped on-prem inference (vLLM / Ollama)

No code changes are required; switch in `.env`:

```env
LLM_PROVIDER=local_openai
EMBEDDING_PROVIDER=local_openai
OCR_PROVIDER=local_openai
LOCAL_OPENAI_BASE_URL=http://10.0.0.20:11434/v1
LOCAL_OPENAI_LLM_MODEL=qwen2.5:14b
LOCAL_OPENAI_EMBEDDING_MODEL=bge-m3
LOCAL_OPENAI_OCR_MODEL=qwen2.5vl:7b

# Langfuse points to an intranet host by default; without keys it degrades to local audit logs
LANGFUSE_HOST=http://127.0.0.1:3000
```

## 4. Public customer service & docs retrieval (kb.owenyuan.dev)

Minimal public deployment for `owenyuan.dev` and `harness.owenyuan.dev`:

```bash
cp .env.production.example .env.production
# Fill DB passwords, JWT/internal/admin/widget keys, model keys, Telegram bot
docker compose --env-file .env.production \
  -f docker-compose.yml -f docker-compose.prod.yml up -d --build
```

- DNS: add an A record for `kb.owenyuan.dev` pointing to the VPS; allow 80/443. Caddy obtains TLS automatically.
- Only 80/443 are exposed; `api`, `gateway`, and `mcp` remain bound to `127.0.0.1`.
- Production startup rejects missing `ADMIN_API_KEY`, `WIDGET_API_KEY`, `INTERNAL_API_TOKEN`, or a wildcard `CORS_ORIGINS`.
- On a fresh database, `infra/init-readonly-role.sh` applies `READONLY_DB_PASSWORD`; existing databases need a one-time `ALTER ROLE readonly_analyst WITH PASSWORD '...'`.

Document ingestion:

```bash
uv run python scripts/sync_docs.py \
  --source ../ai-template \
  --api-base https://kb.owenyuan.dev/rag-api \
  --admin-key "$HUIDA_ADMIN_KEY"
```

The script creates `docs-zh` and `docs-en` public KBs, updates idempotently by SHA-256, and links citations back to `github.com/owenyuan-dev/agent-harness`. Put the two KB IDs into `PUBLIC_WIDGET_KB_IDS` and restart `api`.

Contact form: the widget submits name, contact, message, and the last 10 chat turns; the backend generates category/urgency/summary/suggested reply and pushes to Telegram. Admin query:

```bash
curl -H "X-Admin-Key: $ADMIN_API_KEY" \
  "https://kb.owenyuan.dev/rag-api/api/v1/contact?limit=20"
```

Backups: `scripts/backup_pg.sh` keeps 14 days by default; add it to crontab.

For a complete runbook, see [Public Launch Runbook](./public-launch).
