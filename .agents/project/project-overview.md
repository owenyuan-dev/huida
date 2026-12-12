# AskNest 项目事实源（Project Overview）

> 最后校准：2026-12-12

## 1. 项目定位
AskNest 是面向企业私有化与多端嵌入的一体化 AI 知识库与业务副驾驶引擎，统一整合非结构化混合检索（Hybrid RAG）、结构化安全查数（Text2SQL）、业务工具协议（Streamable HTTP MCP）与高危动作人工审批（Human-in-the-Loop）。

## 2. 技术栈与端口约定
- **核心引擎**：Python 3.12 + `uv` + FastAPI（端口 `8000`）+ LangGraph + Pydantic v2
- **数据与缓存**：ParadeDB / PostgreSQL 18（端口 `5433`，承载 `pgvector` + BM25 + 业务表 + `readonly_analyst` 只读角色）+ Redis 7（端口 `6379`）
- **独立工具服务**：`mcp_server/server.py`（FastMCP Streamable HTTP，端口 `8020`）
- **前端与跨端**：`web/`（Vue 3 + Naive UI，端口 `8088`）、`packages/sdk`、`packages/uni-chat`
- **企业网关（可选）**：`gateway-java/`（Java 21 + Spring Boot 3.4 WebFlux，端口 `8090`）

## 3. 核心高风险红线
1. **Text2SQL 安全**：任何大模型生成的 SQL 必须经过 `src/kb_qa/text2sql/sql_guard.py` AST 只读校验、强制注入 `tenant_id` 与 `LIMIT`，并仅通过 `READONLY_DATABASE_URL` 执行。
2. **异步防阻塞**：新增 `src/kb_qa/agent/` 与流式路由一律使用原生 `async` 驱动，并在 SSE 循环内检测 `await request.is_disconnected()` 及时止损。
3. **评测驱动**：修改检索策略或 Agent 路由后，必须回归 `eval/` 下的 RAG 消融集与 `agent_eval_cases.jsonl`。
