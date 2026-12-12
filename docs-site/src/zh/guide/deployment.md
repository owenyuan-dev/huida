# 部署文档 (Deployment Guide)

## 1. 环境要求 (Prerequisites)

- **操作系统**: Linux (Ubuntu 20.04+), macOS, Windows (WSL2)
- **Node.js**: >= 20.19.0
- **包管理器**: pnpm >= 10.5.0
- **PostgreSQL**: >= 15 (需安装 `pgvector` 扩展)

## 2. 构建与启动 (Build & Start)

### 步骤 1: 安装依赖

在项目根目录执行：

```bash
pnpm install
```

### 步骤 2: 构建项目

```bash
pnpm build
```

此命令会触发所有子包的构建。

### 步骤 3: 启动数据库

确保已安装并运行 PostgreSQL (15+)，并启用 `vector` 扩展。

```sql
CREATE DATABASE huida_db;
\c huida_db
CREATE EXTENSION IF NOT EXISTS vector;
```

初始化数据库 Schema：

```bash
pnpm --filter @huida/core db:push
```

### 步骤 4: 启动后端服务

```bash
cd packages/backend-open
# 复制并配置环境变量
cp .env.example .env
# 启动服务
pnpm start
```

> 生产环境建议使用 PM2: `pm2 start dist/index.js --name huida-backend`

### 步骤 5: 部署管理后台 (Admin Console)

管理后台是纯静态前端项目。

```bash
cd packages/admin-console
pnpm build
```

构建产物位于 `packages/admin-console/dist`。您可以将其部署到 Nginx 或任何静态文件托管服务。

### 步骤 6: 部署前端挂件 (Frontend Widget)

前端构建产物位于 `packages/frontend-widget/dist/ai-chat-widget.umd.js`。
将此文件上传至 CDN 或静态文件服务器，并在您的网站 HTML 中引用：

```html
<script src="https://your-cdn.com/ai-chat-widget.umd.js"></script>
<ai-chat-widget></ai-chat-widget>
```

## 3. 配置参数 (.env)

在 `packages/backend-open/.env` 中配置：

```ini
# 服务端口
PORT=3000

# 数据库连接 (PostgreSQL)
DATABASE_URL="postgresql://user:password@localhost:5432/huida_db?schema=public"

# JWT 密钥
JWT_SECRET="your-super-secret-key"

# OpenAI / LLM 配置
OPENAI_API_KEY=sk-xxxxxxxxxxxxxxxx
OPENAI_BASE_URL=https://api.openai.com/v1
OPENAI_MODEL=gpt-3.5-turbo
```

## 4. 监控与日志 (Monitoring & Logs)

- **日志**: 默认输出到 stdout (控制台)。生产环境建议使用 `pino-pretty` 或直接通过 Docker logs 收集。
- **健康检查**: 可通过 `GET /` 监控服务存活状态。
