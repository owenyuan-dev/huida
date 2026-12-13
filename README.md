# Huida（慧答）— Embeddable Enterprise AI Copilot & Hybrid RAG Platform

> **One `<script>` / `uni-app` Plugin to Embed Enterprise Knowledge QA, Safe Text2SQL Analytics, MCP Business Ops & Human-in-the-Loop Approvals.**
>
> 本仓库统一整合了企业级 Python 混合检索/智能体引擎与原 `huida` 嵌入式挂件、批量导入 CLI 及 VitePress 文档站资产，形成完整的 **ToB 私有化与可嵌入 AI 业务副驾驶旗舰平台**。

---

## 核心架构总览

- **AI 核心引擎（`src/huida/`，Python 3.12 + FastAPI）**：
  - **Hybrid RAG**：ParadeDB 单库（`pgvector` HNSW + Jieba BM25 + RRF + 跨文档多样性 + Cross-Encoder Rerank + 页级智能 OCR + 阈值拒答），已完成 40 题 `E0–E5` 异源 RAGAS 消融实验（`Recall@5 100%`、`Faithfulness 99.6%`）。
  - **Safe Text2SQL（`src/huida/text2sql/`）**：`sqlglot` AST 只读表白名单校验 + 部门权限隔离注入 + PostgreSQL `readonly_analyst` 只读角色纵深防御。
  - **Stateful Multi-Agent & HITL（`src/huida/agent/` + `mcp_server/`）**：LangGraph `AsyncPostgresSaver` 编排 RAG + Text2SQL + Streamable HTTP MCP 业务工具，大额退款等高危写操作自动触发 `interrupt()` 人工审批。
- **多端交付与生态包（`packages/` + `web/` + `gateway-java/` + `docs-site/`）**：
  - `web/`：Vue 3 + Naive UI 知识库管理后台与 Agent 审批工作台
  - `packages/widget/`：吸收自原 `huida` 的 **Shadow DOM 样式完全隔离** 嵌入式聊天挂件（支持亮/暗双主题、中英双语、UMD `<script>` 一行接入）
  - `packages/sdk/`：零依赖 TypeScript 流式与引用客户端 SDK
  - `packages/uni-chat/` & `packages/uni_modules/`：`uni-app` 多端（H5 / 小程序 / App / 鸿蒙）标准聊天组件
  - `packages/cli/`：吸收自原 `huida` 的命令行批量知识库文档导入工具骨架
  - `gateway-java/`：可选 Spring Boot 3.4 WebFlux 企业级 RBAC 鉴权与 SSE 透传网关
  - `docs-site/`：吸收自原 `huida` 的 VitePress 开源文档站骨架
- **AI 协作工程底座**：由根目录 [`AGENTS.md`](./AGENTS.md) 与 [`.agents/`](./.agents/) 驱动（`dev-*` 工作流 + 多栈 Skills + 质量门禁），演进计划见 [docs/PROJECT-ROADMAP.md](./docs/PROJECT-ROADMAP.md)。

## 快速启动

```bash
cp .env.example .env
docker compose -f infra/docker-compose.yml up -d --wait
docker exec -i huida-pg psql -U huida -d huida < src/huida/db/schema.sql
docker exec -i huida-pg psql -U huida -d huida < src/huida/db/agent_biz_schema.sql

uv sync --python 3.12
uv run pytest -v
```
