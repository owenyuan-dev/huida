# 项目架构 (Project Architecture)

## 1. 系统整体架构图 (System Architecture)

```mermaid
graph TD
    User[用户 (User)]
    Admin[管理员 (Admin)]
    
    subgraph Frontend
        Web[管理后台 (Admin Console)]
        Widget[AI 聊天挂件 (Frontend Widget)]
        UniApp[多端应用 (UniApp Plugin)]
    end
    
    subgraph Backend
        API[后端 API (Backend Open)]
        Core[核心服务 (Core Service)]
    end
    
    subgraph Infrastructure
        DB[(PostgreSQL)]
        VectorDB[(pgvector)]
        LLM[大语言模型 (LLM)]
    end

    User --> Widget
    User --> UniApp
    Admin --> Web
    
    Web --> |HTTP/REST| API
    Widget --> |HTTP/REST| API
    UniApp --> |HTTP/REST| API
    
    API --> Core
    Core --> |ORM| DB
    Core --> |Vector Search| VectorDB
    Core --> |Inference| LLM
```

## 2. 技术栈说明 (Tech Stack)

### 后端 (Backend)

- **框架**: Fastify (高性能 Node.js Web 框架)
- **语言**: TypeScript
- **包管理**: pnpm (Monorepo Workspace)
- **数据库**: PostgreSQL (业务数据存储)
- **向量检索**: pgvector (基于 PostgreSQL 的向量数据库扩展)
- **ORM**: Prisma
- **API 文档**: Swagger / OpenAPI

### 前端 (Frontend)

- **管理后台**:
  - **框架**: Vue 3 + Vite
  - **UI 库**: Naive UI
  - **CSS 引擎**: UnoCSS
- **嵌入式挂件**:
  - **框架**: Vue 3 (Web Component / Shadow DOM)
  - **构建**: Vite Library Mode
- **多端应用**:
  - **框架**: UniApp (Vue 3 / UTS)

### AI & 数据 (AI & Data)

- **Embedding 模型**: 本地运行 (Transformer.js) 或 外部 API
- **LLM 适配器**: OpenAI 兼容接口 (支持 GPT-4, GLM-4, DeepSeek 等)
- **RAG 流程**: 
  1. 文本分块 (Splitter)
  2. 向量化 (Embedding)
  3. 混合检索 (Hybrid Search)
  4. 上下文构建 (Context Construction)

## 3. 模块划分及依赖关系 (Modules)

本项目采用 Monorepo 结构，包含以下核心包：

| 包名 (Package) | 路径 | 描述 | 依赖关系 |
|---|---|---|---|
| **@huida/core** | `packages/core` | 核心业务逻辑库 (Auth, RAG, Prisma, LLM) | 无 (底层库) |
| **@huida/common** | `packages/common` | 通用工具库 (DTOs, Types, Utils) | 无 |
| **@huida/backend-open** | `packages/backend-open` | HTTP API 服务端 | 依赖 `@huida/core`, `@huida/common` |
| **@huida/admin-console** | `packages/admin-console` | 系统管理后台前端 | 依赖 `@huida/common` |
| **@huida/frontend-widget** | `packages/frontend-widget` | 可嵌入式 AI 聊天组件 | 依赖 `@huida/common` |
| **@huida/uniapp-plugin** | `packages/uniapp-plugin` | UniApp 移动端插件 | 依赖 `@huida/common` |
| **@huida/docs** | `packages/docs` | 项目文档系统 (VitePress) | 独立 |

## 4. 核心业务流程 (Core Flows)

### 4.1 RAG 问答流程

1. **用户输入**: 用户在 Widget/UniApp 中输入问题。
2. **鉴权**: API 层验证 JWT Token。
3. **向量化**: Core 层调用 `EmbeddingService` 将文本转换为向量。
4. **检索**: 使用向量在 PostgreSQL (pgvector) 中检索最相关的 Top-K 文档片段。
5. **构建 Prompt**: 将检索到的文档片段作为上下文 (Context)，结合用户问题构建 Prompt。
6. **LLM 推理**: 发送 Prompt 给大模型 (通过 `LLMAdapter`)。
7. **响应**: 将 LLM 生成的答案返回给前端。

### 4.2 知识库管理流程

1. **上传**: 管理员在后台上传文件 (PDF/Markdown/Text)。
2. **解析**: 后端解析文件内容 (`ParserService`)。
3. **切片**: 将文本按语义或长度切分为片段 (`SplitterService`)。
4. **入库**: 计算片段向量并存入数据库 (`PgVectorService`)。
