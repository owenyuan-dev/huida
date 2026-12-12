<!--
 * @Date: 2025-12-19 11:01:57
 * @LastEditors: yosan
 * @LastEditTime: 2025-12-22 10:10:00
 * @FilePath: /huida-service/packages/docs/src/zh/guide/development.md
-->

# 开发指南 (Development Guide)

## 1. 环境准备 (Prerequisites)

- **Node.js**: >= 20.19.0
- **pnpm**: >= 10.5.0
- **PostgreSQL**: >= 15 (必须安装 `pgvector` 扩展)
- **Docker** (可选，用于快速启动数据库)

## 2. 快速开始 (Quick Start)

### 2.1 安装依赖

```bash
# 在根目录运行
pnpm install
```

### 2.2 数据库设置

确保 PostgreSQL 正在运行，并配置 `.env` 文件。

```bash
# 仅需运行一次，同步数据库结构
pnpm --filter @huida/core db:push

# 如果需要重新生成 Prisma Client
pnpm --filter @huida/core db:generate
```

### 2.3 启动开发服务器

```bash
# 启动所有服务 (后端 + 前端)
pnpm dev
```

此命令会同时启动：
- Backend Open (API 服务)
- Admin Console (管理后台)
- Frontend Widget (聊天挂件)

## 3. 开发工作流 (Workflow)

### 3.1 跨包开发

由于本项目是 Monorepo，通常需要同时修改 `core` 和 `backend-open`。

1. **修改 Core**: 在 `packages/core` 中添加新的 Service 或 DTO。
2. **构建 Core**: 运行 `pnpm --filter @huida/core build` (通常 TypeScript 配置支持源码引用，但在某些情况下需要构建)。
3. **调用**: 在 `packages/backend-open` 中引用新的 Service。

### 3.2 数据库变更

当修改了 `packages/core/prisma/schema.prisma` 文件后：

```bash
# 1. 将变更应用到数据库
pnpm --filter @huida/core db:push

# 2. 重新生成 Client 类型定义
pnpm --filter @huida/core db:generate
```

### 3.3 代码提交

提交代码前，请确保通过 Lint 和 TypeCheck 检查：

```bash
pnpm lint
pnpm typecheck
```

遵循 Conventional Commits 规范提交：
- `feat`: 新功能
- `fix`: 修复 Bug
- `docs`: 文档变更
- `refactor`: 代码重构

## 4. 最佳实践 (Best Practices)

### 代码规范
- **TypeScript**: 保持 `strict: true`。严禁使用 `any`，必须使用 `@huida/common` 中定义的 DTO。
- **注释**: 核心逻辑必须包含**中文** JSDoc 注释。
- **错误处理**: 使用 `ApiResponse` 统一返回格式，不要直接 throw 原始 Error，应封装为业务异常。

### 安全性
- **Env**: 永远不要提交 `.env` 文件。
- **Secrets**: API Key、数据库密码等敏感信息必须通过环境变量注入。
