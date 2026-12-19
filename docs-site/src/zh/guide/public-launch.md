# 公网上线 Runbook（kb.owenyuan.dev）

## 1. 前置条件

- 境外 VPS：建议 4C8G 起，Docker 24+ 与 Compose v2。
- DNS：`kb.owenyuan.dev` A 记录指向 VPS，放行 80/443（含 UDP 443）。
- 模型：火山方舟 `ARK_API_KEY` 与阿里云百炼 `DASHSCOPE_API_KEY`。
- Telegram：创建 Bot，发送一条消息后通过 `getUpdates` 获取 Chat ID。

## 2. 生成密钥

```bash
openssl rand -hex 32   # POSTGRES_PASSWORD / READONLY_DB_PASSWORD / GATEWAY_JWT_SECRET
openssl rand -hex 32   # INTERNAL_API_TOKEN / ADMIN_API_KEY / WIDGET_API_KEY
cp .env.production.example .env.production
# 填入密钥、模型 Key、Telegram Token/Chat ID，并设置 CONTACT_NOTIFY_ENABLED=true
```

## 3. 首次部署

```bash
./scripts/deploy_prod.sh
curl -fsS https://kb.owenyuan.dev/rag-api/api/v1/health
```

生产启动会拒绝默认数据库密码、缺失密钥、`CORS_ORIGINS=*`、启用通知但缺少 Telegram 配置。

## 4. 文档入库

```bash
HUIDA_ADMIN_KEY='<ADMIN_API_KEY>' \
uv run python scripts/sync_docs.py \
  --source ../ai-template \
  --api-base https://kb.owenyuan.dev/rag-api \
  --admin-key "$HUIDA_ADMIN_KEY"
```

把 `docs-zh`、`docs-en` 的 KB ID 写入 `.env.production`：

```env
PUBLIC_WIDGET_KB_IDS=<zh_id>,<en_id>
# 推荐按语言拆分
PUBLIC_WIDGET_KB_IDS_ZH=<zh_id>
PUBLIC_WIDGET_KB_IDS_EN=<en_id>
```

重启 API：

```bash
docker compose --env-file .env.production -f docker-compose.yml -f docker-compose.prod.yml up -d api
```

## 5. 站点接入

- 文档站：填写 `ai-template/docs/assets/docs-assistant.config.js`：

```js
widgetSrc: 'https://kb.owenyuan.dev/widget/huida-chat-widget.js',
globalName: 'HuidaAiWidget',
apiBase: 'https://kb.owenyuan.dev/rag-api/api/v1',
widgetKey: '<WIDGET_API_KEY>'
```

  推送 `main` 触发 Pages；留空时保持纯静态搜索。
- 官网：按 `packages/widget/examples/nextjs/README.md` 配置 Vercel 环境变量并渲染 `<HuidaWidget />`。

## 6. 冒烟

```bash
HUIDA_BASE_URL=https://kb.owenyuan.dev \
HUIDA_WIDGET_KEY='<WIDGET_API_KEY>' \
HUIDA_ADMIN_KEY='<ADMIN_API_KEY>' \
python3 scripts/smoke_test.py
```

覆盖健康检查、无 Key 拒绝、联系表单、管理员列表、蜜罐、状态更新与 CSV 导出。

## 7. 备份

```bash
./scripts/backup_pg.sh
# crontab: 30 3 * * * cd /opt/huida && ./scripts/backup_pg.sh >> logs/backup.log 2>&1
```

恢复：`gunzip -c backups/huida-*.sql.gz | docker compose ... exec -T paradedb psql -U huida -d huida`。

## 8. 回滚

1. 保留上一版镜像 tag 与 `.env.production`。
2. `docker compose ... down`。
3. 切回旧镜像后 `up -d`；数据库变更均为新增表/列，向后兼容。

## 9. 上线后

- 联系线索后台已内置，下一步可加分配与回复模板。
- Cloudflare/WAF 与 Turnstile。
- 30–50 题文档金标集与夜间 Live 评测。
- Chatwoot 人工收件箱与章节级引用锚点。
