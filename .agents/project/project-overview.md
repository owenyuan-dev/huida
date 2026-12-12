# Huida（慧答）项目事实源（Project Overview）

> 最后校准：2026-12-12

## 1. 项目定位
Huida（慧答）是面向企业私有化部署与多端一行嵌入的 **AI 知识库与业务副驾驶平台**（整合了原 `kb-qa-rag` 的 Python 混合检索/智能体引擎与原 `huida` 的 Shadow DOM 挂件、批量导入 CLI 与 VitePress 文档站）。

## 2. 技术栈与目录映射
- **核心 AI 引擎（`src/kb_qa/`，Port `8000`）**：Python 3.12 + `uv` + FastAPI + LangGraph + Pydantic v2（注：内部 Python 包名暂保留 `kb_qa` 以保持现有 40 题评测脚本与单测 100% 兼容，待 Phase 3 视需要决定是否别名导出 `huida`）
- **数据与缓存（`infra/docker-compose.yml`）**：ParadeDB / PostgreSQL 18（Port `5433`，含 `pgvector` + BM25 + 业务表 + `readonly_analyst` 只读角色）+ Redis 7（Port `6379`）
- **独立业务 MCP Server（`mcp_server/server.py`，Port `8020`）**：FastMCP Streamable HTTP
- **管理后台与审批台（`web/`，Port `8088`）**：Vue 3 + Naive UI
- **可嵌入前端与工具包（`packages/`）**：
  - `packages/widget/`：Shadow DOM 样式隔离 Web 挂件（源自旧 `huida`，待 Phase 3 对接 FastAPI SSE 协议）
  - `packages/sdk/`：TS SDK；`packages/uni-chat/`：uni-app 多端插件
  - `packages/cli/`：知识库批量导入 CLI（源自旧 `huida`，待 Phase 3 对接 FastAPI `/api/v1/documents`）
- **文档站与可选网关**：`docs-site/`（VitePress 开源文档站）、`gateway-java/`（Spring Boot 3.4 WebFlux，Port `8090`）

## 3. 核心高风险红线
1. **Text2SQL 安全**：任何大模型生成的 SQL 必须经过 `src/kb_qa/text2sql/sql_guard.py` AST 只读校验、强制注入 `tenant_id` 与 `LIMIT`，并仅通过 `READONLY_DATABASE_URL` 执行。
2. **异步防阻塞**：新增 `src/kb_qa/agent/` 与流式路由一律使用原生 `async` 驱动，并在 SSE 循环内检测 `await request.is_disconnected()` 及时止损。
3. **评测驱动**：修改检索策略或 Agent 路由后，必须回归 `eval/` 下的 RAG 消融集与 `agent_eval_cases.jsonl`。
