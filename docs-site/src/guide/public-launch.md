# Public Launch Runbook (kb.owenyuan.dev)

## 1. Prerequisites

- Overseas VPS: 4C8G or larger, Docker 24+ and Compose v2.
- DNS: `kb.owenyuan.dev` A record to the VPS; allow 80/443 (including UDP 443).
- Models: Volcengine Ark `ARK_API_KEY` and DashScope `DASHSCOPE_API_KEY`.
- Telegram: create a bot, send it a message, then get the chat ID via `getUpdates`.

## 2. Generate secrets

```bash
openssl rand -hex 32   # POSTGRES_PASSWORD / READONLY_DB_PASSWORD / GATEWAY_JWT_SECRET
openssl rand -hex 32   # INTERNAL_API_TOKEN / ADMIN_API_KEY / WIDGET_API_KEY
cp .env.production.example .env.production
# Fill the secrets, model keys, Telegram token/chat ID, then set CONTACT_NOTIFY_ENABLED=true
```

## 3. First deployment

```bash
./scripts/deploy_prod.sh
curl -fsS https://kb.owenyuan.dev/rag-api/api/v1/health
```

Production startup rejects default DB passwords, missing admin/internal/widget keys, `CORS_ORIGINS=*`, or notifications enabled without Telegram credentials.

## 4. Document ingestion

```bash
HUIDA_ADMIN_KEY='<ADMIN_API_KEY>' \
uv run python scripts/sync_docs.py \
  --source ../ai-template \
  --api-base https://kb.owenyuan.dev/rag-api \
  --admin-key "$HUIDA_ADMIN_KEY"
```

Write the returned `docs-zh` and `docs-en` IDs into `.env.production`:

```env
PUBLIC_WIDGET_KB_IDS=<zh_id>,<en_id>
# Recommended: language-specific routing
PUBLIC_WIDGET_KB_IDS_ZH=<zh_id>
PUBLIC_WIDGET_KB_IDS_EN=<en_id>
```

Restart the API:

```bash
docker compose --env-file .env.production -f docker-compose.yml -f docker-compose.prod.yml up -d api
```

## 5. Site integration

- Docs site: fill `ai-template/docs/assets/docs-assistant.config.js`:

```js
widgetSrc: 'https://kb.owenyuan.dev/widget/huida-chat-widget.js',
globalName: 'HuidaAiWidget',
apiBase: 'https://kb.owenyuan.dev/rag-api/api/v1',
widgetKey: '<WIDGET_API_KEY>'
```

  Push to `main` to trigger Pages. If left empty, the docs site stays static-only.
- Website: follow `packages/widget/examples/nextjs/README.md`, set Vercel env vars, and render `<HuidaWidget />`.

## 6. Smoke test

```bash
HUIDA_BASE_URL=https://kb.owenyuan.dev \
HUIDA_WIDGET_KEY='<WIDGET_API_KEY>' \
HUIDA_ADMIN_KEY='<ADMIN_API_KEY>' \
python3 scripts/smoke_test.py
```

Checks: health, missing-key rejection, contact form, admin list, honeypot, status update, CSV export.

## 7. Backup

```bash
./scripts/backup_pg.sh
# crontab: 30 3 * * * cd /opt/huida && ./scripts/backup_pg.sh >> logs/backup.log 2>&1
```

Restore: `gunzip -c backups/huida-*.sql.gz | docker compose ... exec -T paradedb psql -U huida -d huida`.

## 8. Rollback

1. Keep the previous image tag and `.env.production`.
2. `docker compose ... down`.
3. Switch back to the old image and `up -d`. Schema changes are additive and backward compatible.

## 9. Post-launch backlog

- Contact-lead admin UI is included; next add assignment and reply templates.
- Cloudflare/WAF and Turnstile.
- A 30–50 question docs golden set with nightly live evaluation.
- Chatwoot human inbox and per-section citation anchors.
