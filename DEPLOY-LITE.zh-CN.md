# Huida 低配部署指南

目标：不改业务代码，把 huida 从 6 个容器压到 3–4 个，让 2C4G / 4C4G 服务器也能跑。

## 三档配置

| 档位 | 容器 | 内存目标 | 适用 |
| --- | --- | --- | --- |
| 完整版 `docker-compose.yml` | ParadeDB + Redis + Java + Python + MCP + Nginx | 4–6 GB | 完整企业功能、正式生产 |
| 低配版 `docker-compose.lite.yml` | pgvector + Java + Python + Nginx | 2.5–3 GB | 2C4G/4C4G，保留 JWT/RBAC、Agent、Text2SQL、审批台 |
| 极简版 `docker-compose.rag-only.yml` | pgvector + Python + Nginx | 1.5–2 GB | 2C2G/2C4G，官网 AI 客服、只读知识库问答 |

## 关键裁剪

- **ParadeDB → pgvector**：`pgvector/pgvector:pg17` 替代 ParadeDB，镜像从约 1.6GB 降到约 400MB。BM25 不可用时，`repository_documents.py` 会自动回退到 Python `jieba + rank-bm25`，检索仍可用，但大语料下 CPU/内存会更高。
- **去掉 Redis**：Java 限流自动回退本地滑动窗；Python 公网配额 `fail-open`。公网入口保留 Nginx 限流，建议再加 Cloudflare/WAF。
- **去掉 MCP**：不影响知识库上传、检索、问答，也不影响 Agent 的订单/库存/退款工具（这些走 `JavaBizClient` 直连 Java）；只影响外部 MCP 客户端接入。
- **去掉 Java 网关（仅极简版）**：保留 RAG/知识库/挂件，失去真实 JWT/RBAC、审批台、Text2SQL；管理后台登录使用前端 mock，不建议直接暴露公网。
- **限制内存**：Postgres `shared_buffers`、JVM `-Xmx`、容器 `mem_limit` 均已收紧，避免小机器被单个进程吃满。

## 低配版启动（2C4G 起）

```bash
cp .env.lite.example .env.lite
# 填写 POSTGRES_PASSWORD / READONLY_DB_PASSWORD / 三个密钥 / DASHSCOPE_API_KEY

docker compose --env-file .env.lite -f docker-compose.lite.yml up -d --build

curl -fsS http://127.0.0.1:8088/rag-api/api/v1/health
```

访问 `http://127.0.0.1:8088`。生产环境把 `.env.lite` 的 `APP_ENV` 改为 `production`，并改 `CORS_ORIGINS` 为真实域名。

## 极简版启动（2C2G 可试）

```bash
docker compose --env-file .env.lite -f docker-compose.rag-only.yml up -d --build

curl -fsS http://127.0.0.1:8088/rag-api/api/v1/health
```

适合：官网 AI 客服、只读知识库问答、内网演示。不适合需要登录、部门权限、审批、Text2SQL 的正式企业场景。

## 小机器注意事项

1. **不要在 2C4G 上直接 `--build`**：Java Maven、Python 依赖、Vite 构建同时跑容易 OOM。建议本机/CI 构建后推镜像，或在服务器加 4GB swap 后串行构建。
2. **首次启动顺序**：Postgres 健康 → Java 健康 → Python 健康 → Nginx。首次约 30–60 秒。
3. **上传大 PDF**：`MAX_UPLOAD_SIZE_MB=50`，解析失败时先降低页数/分批上传；OCR 页数越多越吃内存。
4. **备份**：至少每日 `pg_dump`；`./data` 与 `pg_data` 卷一起备份。
5. **公网安全**：只暴露 80/443；`api`/`gateway`/`postgres` 保持 `127.0.0.1` 绑定；生产必须替换所有默认密钥。

## 同机并行 dev / prod

用 Compose 项目名隔离容器与数据卷，dev 覆盖端口，避免和 prod 抢 8088/8000/5433：

```bash
# prod：公网客服/演示，只跑 rag-only
APP_ENV=production WEB_PORT=8088 API_PORT=8000 POSTGRES_PORT=5433 \
  docker compose -p huida-prod --env-file .env.prod -f docker-compose.rag-only.yml up -d

# dev：按需启动 lite，占用另一组端口
WEB_PORT=8089 API_PORT=8001 POSTGRES_PORT=5434 \
  docker compose -p huida-dev --env-file .env.dev -f docker-compose.lite.yml up -d
```

两个项目的数据卷分别是 `huida-prod_huida_lite_pg_data` 和 `huida-dev_huida_lite_pg_data`，互不影响。

## 回退

```bash
docker compose --env-file .env.lite -f docker-compose.lite.yml down
# 或
docker compose --env-file .env.lite -f docker-compose.rag-only.yml down
```

数据卷名为 `huida_lite_pg_data`，切换档位不会丢数据。若要回到完整版，请先把该卷数据迁移到完整版的 `pg_data` 卷，或重新灌库。
