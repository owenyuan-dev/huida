# Huida（慧答）— 项目总览（Project Overview）

> 最后校准：2026-12-13

## 1. 项目定位

Huida（慧答）是面向**单企业私有化内网部署**与多端一行嵌入的 **AI 知识库与业务副驾驶平台**：由 Java（Spring Boot 3.4 WebFlux）承担核心业务、部门/密级 RBAC 与交易悲观锁，Python（FastAPI + LangGraph）纯做 AI 调用、Hybrid RAG、Safe Text2SQL 与多智能体编排，配套 Vue 3 管理后台、Shadow DOM 嵌入式挂件、多端 SDK、批量导入 CLI 及 VitePress 文档站。

## 2. 技术栈与目录映射

| 模块 / 目录 | 技术栈与职责 | 端口 |
| :--- | :--- | :---: |
| `src/huida/` | Python 3.12 + `uv` + FastAPI + LangGraph (HITL) + Pydantic v2 + Hybrid RAG (pgvector + BM25 + 密级 ACL) + sqlglot Text2SQL + OpenAI 兼容模型层（云端 API / 内网 vLLM & Ollama） | `8000` |
| `mcp_server/server.py` | 独立业务 FastMCP Streamable HTTP Server（异步桥接 Java 内部业务 API） | `8020` |
| `gateway-java/` | Java 17/21 + Spring Boot 3.4 WebFlux 企业业务与安全治理核心（JWT/RBAC、部门/密级权限、Reactive Redis 限流、退款悲观锁、SSE 透传） | `8090` |
| `web/` | Vue 3.5 + Naive UI + Pinia + Vite 7 管理后台与人工审批台（RAG/Agent 流式接口封装于 `web/src/api/`） | `8001`（开发）/ `8088`（Docker） |
| `packages/widget/` | Vue 3 Shadow DOM 样式隔离单文件 UMD 可嵌入 Web 挂件 | — |
| `packages/sdk/` | `@huida/sdk` 零依赖跨端 TypeScript SDK（Web / 管理后台 / 小程序 / App） | — |
| `packages/cli/` | `@huida/cli` 知识库批量导入 CLI 工具 | — |
| `packages/uni-chat/` | uni-app 多端对话插件 | — |
| `docs-site/` | VitePress 开源文档站 | — |
| `eval/` | RAG 黄金评测集（`eval/golden_set.jsonl`）、消融实验脚本（`eval/run_ablation.py`）与 30 条单企业 Agent 评测集（`eval/agent_eval_cases.jsonl` / `eval/run_agent_eval.py`） | — |
| `docker-compose.yml` | 全栈私有化编排：ParadeDB / PostgreSQL 18（`5433`，初始化见 `src/huida/db/schema.sql` 与 `src/huida/db/agent_biz_schema.sql`）+ Redis 7（`6379`）+ Java 网关（`8090`）+ Python AI 引擎（`8000`）+ FastMCP（`8020`）+ Nginx 前端（`8088`） | `5433` / `6379` |

## 3. 核心高风险链路（改动必标 High Risk）

1. **Text2SQL 纵深防御**：大模型生成的 SQL 必须经过 `src/huida/text2sql/sql_guard.py` AST 只读校验、强制注入部门权限过滤与 `LIMIT`，并仅通过 `READONLY_DATABASE_URL` 只读角色连接执行。
2. **异步防阻塞与流式止损**：`src/huida/` 与 `mcp_server/` 的异步路由严禁调用同步阻塞客户端；SSE 流式循环必须检查 `await request.is_disconnected()` 及时止损。
3. **MCP 鉴权隔离**：`mcp_server/server.py` 所有 Tool 仅接收业务参数，部门/密级与调用者身份通过服务端 `ContextVar` 注入，严禁暴露为 LLM 可控入参。
4. **评测驱动门禁**：修改切块策略、检索权重、Prompt 或 Agent 路由后，必须回归 `eval/run_ablation.py` 与 `eval/run_agent_eval.py --mode mock`。
5. **WebFlux 响应式与事务红线**：`gateway-java/` 透传 SSE 严禁在 Reactor 线程内调用 `.block()`；阻塞 JDBC 与 `FOR UPDATE` 短事务须调度至 `Schedulers.boundedElastic()`，严禁在 `@Transactional` 内调 Python AI 接口。
