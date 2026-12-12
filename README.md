# AskNest — Embeddable Enterprise AI Copilot & Hybrid RAG Engine

> **One `<script>` / `uni-app` Plugin to Embed Enterprise Knowledge QA, Safe Text2SQL Analytics, MCP Business Ops & Human-in-the-Loop Approvals.**

## Core Architecture

- **AI Engine (`src/kb_qa/`, Python 3.12 + FastAPI)**:
  - **Hybrid RAG**: Single-DB ParadeDB (`pgvector` HNSW + Jieba BM25 + RRF + Cross-Document Diversity + Cross-Encoder Rerank + Smart Page-Level OCR + Threshold Refusal), benchmarked on 40-case `E0–E5` heterogeneous RAGAS ablation (`Recall@5 100%`, `Faithfulness 99.6%`).
  - **Safe Text2SQL (`src/kb_qa/text2sql/`)**: `sqlglot` AST read-only whitelist + tenant isolation injection + PostgreSQL `readonly_analyst` defense-in-depth role.
  - **Stateful Multi-Agent & HITL (`src/kb_qa/agent/` + `mcp_server/`)**: LangGraph `AsyncPostgresSaver` orchestrating RAG + Text2SQL + Streamable HTTP MCP tools with `interrupt()` human approval on high-value refunds.
- **Multi-End Delivery**:
  - `web/`: Vue 3 + Naive UI Admin & Agent Approval Console
  - `packages/sdk` & Web Widget: Zero-dependency `<script>` embeddable customer copilot
  - `packages/uni-chat`: Multi-platform `uni-app` component (H5 / Mini-Program / App / HarmonyOS)
  - `gateway-java/`: Optional Spring Boot 3.4 WebFlux enterprise RBAC & SSE streaming gateway
- **AI Engineering Harness**: Governed by [`AGENTS.md`](./AGENTS.md) and [`.agents/`](./.agents/) (`dev-*` workflows, multi-stack skills & automated quality hooks).

## Quick Start

```bash
cp .env.example .env
docker compose -f infra/docker-compose.yml up -d --wait
docker exec -i kb-qa-pg psql -U kbqa -d kbqa < src/kb_qa/db/schema.sql
docker exec -i kb-qa-pg psql -U kbqa -d kbqa < src/kb_qa/db/agent_biz_schema.sql

uv sync --python 3.12
uv run pytest -v
```
