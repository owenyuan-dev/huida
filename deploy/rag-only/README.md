# Huida rag-only 生产部署（官网客服 / 知识库问答）

这套配置只启动 **PostgreSQL(pgvector) + Python AI + Nginx + Caddy**，不启动 Java 网关、Redis、MCP。适合 2C4G / 4C8G VPS，对外提供：

- 官网挂件问答（`/widget/*` + `/rag-api/*`）
- 知识库上传、解析、检索、问答
- 联系表单与线索
- 管理台（Caddy Basic Auth 保护）

## 1. 前置条件

- VPS：2C4G 起；4C8G 更稳。
- Docker 24+、Compose v2。
- 域名 A 记录指向 VPS，放行 80/443（含 UDP 443）。
- 服务器安全组只开放 22（建议只对 Tailscale/固定 IP）、80、443。

## 2. 填写环境变量

```bash
cd deploy/rag-only
cp .env.prod.example .env.prod
mkdir -p data logs
sudo chown -R 10001:10001 data
```

生成密钥：

```bash
openssl rand -hex 32   # POSTGRES_PASSWORD / READONLY_DB_PASSWORD / INTERNAL_API_TOKEN / ADMIN_API_KEY / WIDGET_API_KEY
```

生成管理台 Basic Auth 密码：

```bash
docker run --rm caddy:2.11-alpine caddy hash-password --plaintext '你的密码'
```

把输出写进 `ADMIN_BASIC_AUTH_HASH`。注意：**bcrypt hash 里的 `$` 在 Compose `.env` 中要写成 `$$`**，例如 `$$2a$$14$$...`。

同时填写：

- `KB_DOMAIN` / `ACME_EMAIL`
- `POSTGRES_PASSWORD` / `READONLY_DB_PASSWORD`
- `INTERNAL_API_TOKEN` / `ADMIN_API_KEY` / `WIDGET_API_KEY`
- `CORS_ORIGINS`（必须包含官网实际域名）
- `DASHSCOPE_API_KEY`
- 可选：`PUBLIC_WIDGET_KB_IDS`（灌库后再填）

> 数据库密码建议只用 URL 安全字符（字母/数字/`-`/`_`），否则 Compose 里的 `DATABASE_URL` 需要 URL 编码。

## 3. 启动

```bash
docker compose --env-file .env.prod -f docker-compose.yml up -d --build
```

2C4G 首次构建容易 OOM：建议加 4GB swap，或在本机/CI 构建后推镜像到 GHCR/TCR，再在服务器 pull。

检查：

```bash
curl -fsS https://kb.example.com/rag-api/api/v1/health
docker compose --env-file .env.prod -f docker-compose.yml ps
```

> 如果前面套了 Cloudflare 代理：SSE 长连接需要应用层心跳，Cloudflare 对空闲 HTTP 请求约有 100 秒超时。huida 的流式接口会持续输出事件；仍建议在网关层保留断线重连。

> 如果经常上传大 PDF / 开启 OCR：把 `docker-compose.yml` 里 `api` 的 `mem_limit` 调到 `1536m`，并确保 VPS 至少 4 GB，最好 8 GB。

## 4. 灌库并启用挂件

管理台：`https://kb.example.com/`（Caddy Basic Auth）。

管理台页面登录仍是前端 mock（默认 `admin / 123456` 即可进入），真正的入口保护是 Caddy Basic Auth；进入后在浏览器控制台设置管理员 Key：

```js
localStorage.setItem('huida_admin_key', '<ADMIN_API_KEY>')
```

否则知识库列表、上传等管理接口会返回 401。公开挂件不受影响。

上传文档后，把知识库 ID 写入 `.env.prod`：

```env
PUBLIC_WIDGET_KB_IDS=1
# 或按语言拆分
PUBLIC_WIDGET_KB_IDS_ZH=1
PUBLIC_WIDGET_KB_IDS_EN=2
```

重启 API：

```bash
docker compose --env-file .env.prod -f docker-compose.yml up -d api
```

官网挂件：

```html
<script
  src="https://kb.example.com/widget/huida-widget.js"
  data-api-base="https://kb.example.com/rag-api/api/v1"
  data-widget-key="<WIDGET_API_KEY>"
  data-mode="float"
  data-title="企业知识库智能客服"
></script>
```

## 5. 冒烟测试

```bash
HUIDA_BASE_URL=https://kb.example.com/rag-api \
HUIDA_WIDGET_KEY='<WIDGET_API_KEY>' \
HUIDA_ADMIN_KEY='<ADMIN_API_KEY>' \
python3 ../../scripts/smoke_test.py
```

## 6. 备份

```bash
chmod +x backup_pg.sh
./backup_pg.sh
```

脚本会同时备份 `pg_dump` 和 `data/`（上传文件）；恢复时：

```bash
gunzip -c backups/huida-YYYY-MM-DD_HHMMSS.sql.gz \
  | docker compose --env-file .env.prod -f docker-compose.yml exec -T postgres psql -U huida -d huida
tar -xzf backups/huida-data-YYYY-MM-DD_HHMMSS.tar.gz -C .
```

加入 crontab：

```cron
30 3 * * * cd /opt/huida/deploy/rag-only && ./backup_pg.sh >> logs/backup.log 2>&1
```

备份文件在 `deploy/rag-only/backups/`，默认保留 14 天。建议再同步到 Cloudflare R2 / Backblaze B2。

## 7. 更新与回滚

```bash
# 更新
docker compose --env-file .env.prod -f docker-compose.yml up -d --build

# 回滚：保留上一版镜像 tag / .env.prod / 数据库 dump 后，切回旧 compose 或旧镜像
docker compose --env-file .env.prod -f docker-compose.yml down
```

## 8. 这套配置刻意不做的事

- 不启动 Java 网关：没有 JWT/RBAC、审批台、Text2SQL。
- 不启动 Redis：Python 公网配额 fail-open，靠 Caddy/Nginx/Cloudflare 限流。
- 不启动 MCP：外部 MCP 客户端不可用；不影响知识库/RAG。
- 管理台登录是前端 mock：真正的入口保护由 Caddy Basic Auth 承担；管理 API 仍要 `X-Admin-Key`。
