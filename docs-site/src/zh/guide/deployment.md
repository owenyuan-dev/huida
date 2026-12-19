# 私有化容器部署指南

## 1. 一键启动默认双后端拓扑

根目录 `docker-compose.yml` 默认编排 6 个核心容器：
- `paradedb`（PostgreSQL 18 + pgvector + ParadeDB 中文 BM25，初始化加载 `schema.sql` 与 `agent_biz_schema.sql`）
- `redis`（Redis 7，支撑 Java Reactive Lua 原子令牌桶限流）
- `gateway`（Spring Boot 4.2 WebFlux 非 root 镜像，`:8090`）
- `api`（Python 3.12 多阶段非 root 镜像，`:8000`）
- `mcp`（FastMCP 业务桥接，`:8020`）
- `web`（Nginx + Vue 3，`:8088`，已配置 `/gateway-api/` 与 `/rag-api/` SSE 零缓冲反代）

```bash
cp .env.example .env
# 务必替换生产密钥：GATEWAY_JWT_SECRET、INTERNAL_API_TOKEN、ADMIN_API_KEY
# 并设置 APP_ENV=production（未配置管理密钥时 Python 管理接口将 Fail-Closed）
docker compose up -d --build
```

> 管理台调用 Python 管理接口时，需在浏览器控制台执行
> `localStorage.setItem('huida_admin_key', '<ADMIN_API_KEY>')`（或通过 CLI 的 `HUIDA_ADMIN_API_KEY` 环境变量）。
> 生产环境未配置 `ADMIN_API_KEY` 时，管理接口会返回 503 而不是静默放行。

## 2. Nginx SSE 零缓冲反代配置核验

`web/nginx.conf` 对 `/gateway-api/` 与 `/rag-api/` 均强制启用：
- `proxy_http_version 1.1;`
- `proxy_set_header Connection "";`
- `proxy_buffering off;`
- `proxy_cache off;`
- `gzip off;`
- `proxy_read_timeout 300s;`

确保 LLM Token 流与 HITL 挂起事件毫秒级透传至浏览器，无攒包延迟。

## 3. 纯内网 Air-Gapped 本地推理切换（vLLM / Ollama）

无需改动任何代码，在 `.env` 中切换即可：

```env
LLM_PROVIDER=local_openai
EMBEDDING_PROVIDER=local_openai
OCR_PROVIDER=local_openai
LOCAL_OPENAI_BASE_URL=http://10.0.0.20:11434/v1
LOCAL_OPENAI_LLM_MODEL=qwen2.5:14b
LOCAL_OPENAI_EMBEDDING_MODEL=bge-m3
LOCAL_OPENAI_OCR_MODEL=qwen2.5vl:7b

# Langfuse 默认指向内网地址；未配置 Key 时自动静默降级为本地结构化脱敏审计日志
LANGFUSE_HOST=http://127.0.0.1:3000
```

## 4. 公网客服与文档检索（kb.owenyuan.dev）

面向官网 `owenyuan.dev` 与文档站 `harness.owenyuan.dev` 的最小公网部署：

```bash
cp .env.production.example .env.production
# 填写数据库密码、JWT/内部/管理员/Widget 密钥、模型 Key、Telegram Bot
docker compose --env-file .env.production \
  -f docker-compose.yml -f docker-compose.prod.yml up -d --build
```

- DNS：为 `kb.owenyuan.dev` 添加 A 记录指向 VPS，放行 80/443；Caddy 自动签发证书。
- 只暴露 80/443；`api`、`gateway`、`mcp` 仍只绑定 `127.0.0.1`。
- 生产启动会校验 `ADMIN_API_KEY`、`WIDGET_API_KEY`、`INTERNAL_API_TOKEN`、`CORS_ORIGINS`，缺失或使用 `*` 时拒绝启动。
- 全新数据库会由 `infra/init-readonly-role.sh` 用 `READONLY_DB_PASSWORD` 覆盖只读账号密码；已有数据库需手动执行一次 `ALTER ROLE readonly_analyst WITH PASSWORD '...'`。

文档入库：

```bash
uv run python scripts/sync_docs.py \
  --source ../ai-template \
  --api-base https://kb.owenyuan.dev/rag-api \
  --admin-key "$HUIDA_ADMIN_KEY"
```

脚本会创建 `docs-zh` 与 `docs-en` 两个公开知识库，按 SHA-256 幂等更新，并把引用链接回 `github.com/owenyuan-dev/agent-harness`。将两个 KB ID 填入 `.env.production` 的 `PUBLIC_WIDGET_KB_IDS` 后重启 `api`。

联系表单：挂件联系弹窗会提交称呼、联系方式、留言与最近 10 轮对话；后端调用 LLM 生成分类/紧急度/摘要/建议回复，并推送到 Telegram。管理员可查询：

```bash
curl -H "X-Admin-Key: $ADMIN_API_KEY" \
  "https://kb.owenyuan.dev/rag-api/api/v1/contact?limit=20"
```

备份：`scripts/backup_pg.sh` 默认保留 14 天，建议加入 crontab 每日执行。
