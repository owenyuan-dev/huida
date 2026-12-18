# 公网上线 Runbook（kb.owenyuan.dev）

> English: [Public Launch Runbook (English)](./public-launch-runbook.en.md)

## 1. 前置条件

- 境外 VPS：建议 4C8G 起，安装 Docker 24+ 与 Compose v2。
- DNS：`kb.owenyuan.dev` A 记录指向 VPS；放行 80/443（含 UDP 443）。
- 模型：火山方舟 `ARK_API_KEY` 与阿里云百炼 `DASHSCOPE_API_KEY`。
- Telegram：创建 Bot 获取 Token，向目标会话发送一条消息后通过 `getUpdates` 获取 Chat ID。

## 2. 生成密钥

```bash
openssl rand -hex 32   # POSTGRES_PASSWORD / READONLY_DB_PASSWORD / GATEWAY_JWT_SECRET
openssl rand -hex 32   # INTERNAL_API_TOKEN / ADMIN_API_KEY / WIDGET_API_KEY
cp .env.production.example .env.production
# 填入上述密钥、模型 Key、Telegram Token/Chat ID，并设置 CONTACT_NOTIFY_ENABLED=true
```

## 3. 首次部署

```bash
./scripts/deploy_prod.sh
curl -fsS https://kb.owenyuan.dev/rag-api/api/v1/health
```

生产启动会拒绝：默认数据库密码、缺失的管理/内部/Widget 密钥、`CORS_ORIGINS=*`、启用通知但缺少 Telegram 配置。

## 4. 文档入库

```bash
HUIDA_ADMIN_KEY='<ADMIN_API_KEY>' \
uv run python scripts/sync_docs.py \
  --source ../ai-template \
  --api-base https://kb.owenyuan.dev/rag-api \
  --admin-key "$HUIDA_ADMIN_KEY"
```

记录输出的 `docs-zh`、`docs-en` KB ID，写入 `.env.production`：

```env
PUBLIC_WIDGET_KB_IDS=<zh_id>,<en_id>
# 或按语言拆分（推荐）
PUBLIC_WIDGET_KB_IDS_ZH=<zh_id>
PUBLIC_WIDGET_KB_IDS_EN=<en_id>
```

重启 API：`docker compose --env-file .env.production -f docker-compose.yml -f docker-compose.prod.yml up -d api`。

## 5. 站点接入

- 文档站：填写 `ai-template/docs/assets/docs-assistant.config.js`：

```js
widgetSrc: 'https://kb.owenyuan.dev/widget/huida-chat-widget.js',
globalName: 'HuidaAiWidget',
apiBase: 'https://kb.owenyuan.dev/rag-api/api/v1',
widgetKey: '<WIDGET_API_KEY>'
```

  提交后推送到 `main` 触发 Pages；未填写时文档站保持纯静态搜索。
- 官网：按 `packages/widget/examples/nextjs/README.md` 配置 Vercel 环境变量并渲染 `<HuidaWidget />`。

## 6. 冒烟清单

可执行脚本：

```bash
HUIDA_BASE_URL=https://kb.owenyuan.dev \
HUIDA_WIDGET_KEY='<WIDGET_API_KEY>' \
HUIDA_ADMIN_KEY='<ADMIN_API_KEY>' \
python3 scripts/smoke_test.py
```

```bash
# 无 Key 应 401/503
curl -i -X POST https://kb.owenyuan.dev/rag-api/api/v1/chat \
  -H 'Content-Type: application/json' -d '{"question":"test"}'

# 带 Key 应返回答案与 citations.source_url
curl -sS -X POST https://kb.owenyuan.dev/rag-api/api/v1/chat \
  -H 'Content-Type: application/json' -H "X-Widget-Key: $WIDGET_API_KEY" \
  -d '{"question":"如何安装 agent-harness"}' | head -c 1000

# 联系表单应返回 request_id，并触发 Telegram
curl -sS -X POST https://kb.owenyuan.dev/rag-api/api/v1/contact \
  -H 'Content-Type: application/json' -H "X-Widget-Key: $WIDGET_API_KEY" \
  -d '{"name":"测试","contact":"test@example.com","message":"这是一条上线测试留言","consent":true}'
```

## 7. 备份

```bash
./scripts/backup_pg.sh
# crontab: 30 3 * * * cd /opt/huida && ./scripts/backup_pg.sh >> logs/backup.log 2>&1
```

恢复：`gunzip -c backups/huida-*.sql.gz | docker compose ... exec -T paradedb psql -U huida -d huida`。

## 8. 回滚

1. 保留上一版镜像 tag 与 `.env.production`。
2. `docker compose ... down`。
3. 切回旧镜像后 `up -d`；数据库变更均为新增表/列，可向后兼容。

## 9. P1（上线后）

- 管理后台留言列表页与状态流转 UI。
- Cloudflare/WAF 与 Turnstile。
- 文档金标集（30–50 问）与夜间 Live 评测。
- 引用锚点精确到章节，Chatwoot 人工收件箱。
