# 私有化容器部署指南

## 1. 一键启动默认双后端拓扑

根目录 `docker-compose.yml` 默认编排 6 个核心容器：
- `paradedb`（PostgreSQL 18 + pgvector + ParadeDB 中文 BM25，初始化加载 `schema.sql` 与 `agent_biz_schema.sql`）
- `redis`（Redis 7，支撑 Java Reactive Lua 原子令牌桶限流）
- `gateway`（Spring Boot 3.4 WebFlux 非 root 镜像，`:8090`）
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
