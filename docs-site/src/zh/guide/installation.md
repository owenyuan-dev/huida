# 安装指南

## 前置要求

- Node.js >= 20.19.0
- pnpm >= 10.5.0
- PostgreSQL >= 15.0 (需安装 pgvector 插件)

## 安装步骤

1. **克隆代码仓库**

```bash
git clone https://github.com/your-repo/huida-service.git
cd huida-service
```

2. **安装依赖**

```bash
pnpm install
```

3. **环境配置**

在 `packages/backend-open` 和 `packages/core` 目录下根据示例创建 `.env` 文件。通常你需要配置数据库连接字符串。

```bash
cp packages/backend-open/.env.example packages/backend-open/.env
cp packages/core/.env.example packages/core/.env
```

请确保 `.env` 中的 `DATABASE_URL` 指向您的本地 PostgreSQL 数据库。

4. **数据库准备**

请确保您已在本地 PostgreSQL 中创建了数据库，并启用了 `vector` 插件：

```sql
CREATE DATABASE huida_db;
\c huida_db
CREATE EXTENSION IF NOT EXISTS vector;
```

5. **初始化数据库 Schema**

使用 Prisma 同步数据库结构（在 core 包中执行）：

```bash
pnpm --filter @huida/core db:push
```

6. **启动开发服务器**

在根目录运行以下命令，将同时启动 Backend API、Admin Console 和 Frontend Widget：

```bash
pnpm dev
```

或者，您可以分别启动各个服务：

```bash
# 仅启动后端
pnpm --filter @huida/backend-open dev

# 仅启动管理后台
pnpm --filter @huida/admin-console dev

# 仅启动聊天挂件
pnpm --filter @huida/frontend-widget dev
```
