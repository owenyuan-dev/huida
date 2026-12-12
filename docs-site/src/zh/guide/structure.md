# 目录结构说明 (Directory Structure)

## 1. 完整树状结构 (Full Tree)

```
huida-service/
├── packages/                  # Monorepo 子包目录
│   ├── common/                # [通用] 共享类型与工具
│   │   ├── src/
│   │   │   ├── types/         # DTOs 和接口定义
│   │   │   ├── utils/         # 通用工具函数
│   │   │   └── client/        # 前端 SDK
│   │
│   ├── core/                  # [核心] 共享业务逻辑库
│   │   ├── prisma/            # 数据库 Schema
│   │   ├── src/
│   │   │   ├── services/      # 核心服务 (Auth, RAG, Vector)
│   │   │   ├── repositories/  # 数据访问层
│   │   │   ├── middlewares/   # 认证中间件
│   │   │   ├── utils/         # 日志与配置
│   │   │   ├── jobs/          # 异步任务
│   │   │   └── entities/      # 实体定义
│   │
│   ├── backend-open/          # [后端] Fastify API 服务
│   │   ├── src/
│   │   │   ├── index.ts       # 服务入口
│   │   │   ├── api/           # 路由定义 (Routes)
│   │   │   └── controllers/   # 控制器 (Controllers)
│   │   └── .env               # 环境变量
│   │
│   ├── admin-console/         # [后台] 管理员控制台
│   │   ├── src/
│   │   │   ├── views/         # 页面视图
│   │   │   ├── store/         # 状态管理 (Pinia)
│   │   │   └── service/       # API 请求层
│   │
│   ├── frontend-widget/       # [前端] 嵌入式挂件
│   │   ├── src/
│   │   │   ├── components/    # Vue 组件
│   │   │   └── App.vue        # 挂件入口
│   │
│   ├── uniapp-plugin/         # [移动端] UniApp 插件
│   │   ├── uni_modules/       # 插件模块
│   │
│   └── docs/                  # [文档] VitePress 文档站
│       ├── .vitepress/        # 文档配置
│       └── src/               # 文档内容
│
├── pnpm-workspace.yaml        # Workspace 配置
├── tsconfig.base.json         # 统一 TypeScript 配置
├── .eslintrc.js               # ESLint 配置
├── .prettierrc                # Prettier 配置
└── package.json               # 根项目配置
```

## 2. 关键模块说明 (Key Modules)

### Common 包 (`@huida/common`)
- **作用**: 存放前后端共用的数据类型 (DTOs)、常量和工具函数，确保接口定义的一致性。
- **关键文件**: `src/types/api/*.ts` (接口定义), `src/utils/response.ts` (统一响应格式)。

### Core 包 (`@huida/core`)
- **作用**: 封装所有核心业务逻辑，不依赖具体的 HTTP 框架，方便在不同入口（API、Job）复用。
- **关键服务**:
  - `RAGService`: 协调检索增强生成的全流程。
  - `PgVectorService`: 封装向量数据库操作。
  - `AuthService`: 处理用户注册、登录和 Token 签发。
  - `Prisma`: 数据库 ORM 管理。

### Backend Open 包 (`@huida/backend-open`)
- **作用**: 对外暴露 HTTP 接口，负责请求参数校验、调用 Core 服务并返回响应。
- **架构模式**: Controller-Service 模式，Controller 层只负责 HTTP 交互，业务逻辑下沉至 Core。

### Admin Console 包 (`@huida/admin-console`)
- **作用**: 提供可视化的知识库管理、用户管理和系统配置界面。
- **技术**: 基于 Naive UI Admin 模板定制，使用 Vue 3 + Vite。

### Frontend Widget 包 (`@huida/frontend-widget`)
- **作用**: 可嵌入到任何网站的 AI 聊天挂件，基于 Shadow DOM 隔离样式。

### UniApp Plugin 包 (`@huida/uniapp-plugin`)
- **作用**: 专为 UniApp 开发的聊天组件，支持多端发布。

## 3. 开发规范 (Development Standards)

- **代码风格**: 统一使用 ESLint + Prettier，提交前通过 Husky 自动检查。
- **分支管理**: 遵循 Git Flow，Feature 分支开发，PR 合并至 develop/main。
- **提交规范**: 遵循 Conventional Commits (如 `feat: add rag service`, `fix: auth middleware`)。
