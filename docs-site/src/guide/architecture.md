# Dual-Backend Architecture & Security Whitepaper

## 1. Why single-enterprise private deployment with Java/Python separation

Drawing on open-source enterprise knowledge-base practice (Onyx, RAGFlow, MaxKB), the core requirements are **data never leaves the intranet, permissions never cross boundaries, business writes stay consistent, and deployment stays lightweight**:

1. **Java business-governance core (`gateway-java/`, Spring Boot 4.2 WebFlux `:8090`)**:
   - Unified BFF entry: JWT authentication, department RBAC, and maximum security-level derivation (`allowed_departments`, `max_security_level`).
   - Reactive Redis atomic Lua token-bucket rate limiting (no `.block()`; graceful degradation when Redis is unavailable).
   - Sole writer for core business tables (`departments` / `products` / `orders` / `approval_tasks`). Refunds use `@Transactional(rollbackFor = Exception.class)` + `SELECT ... FOR UPDATE` + `BigDecimal` + a partial unique index to prevent double refunds.
   - Human approval workbench: commit the order and approval row in a short `boundedElastic` transaction first, then asynchronously resume the LangGraph session in Python.
2. **Python pure AI engine (`src/huida/`, FastAPI + Python 3.12 `:8000`)**:
   - Hybrid RAG (OCR / parent-child chunking / pgvector + ParadeDB BM25 + RRF + cross-encoder rerank). Retrieval SQL always pushes down `department_code` and `security_level <= :max_security_level` pre-filters.
   - Safe Text2SQL: `sqlglot` AST read-only allowlist + forced `Paren` wrapping with `department_code IN (...)` (blocks `OR 1=1` and CTE masking) + `readonly_analyst` read-only pool + 5s timeout.
   - LangGraph multi-agent orchestration with `AsyncPostgresSaver` HITL `interrupt()` / `Command(resume)` and client-disconnect cancellation.
   - OpenAI-compatible model layer with one-switch on-prem `vLLM / Ollama` (`local_openai`).
3. **Standalone MCP business bridge (`mcp_server/server.py` `:8020`)**:
   - Pure async `httpx.AsyncClient` bridge to Java `/internal/v1/*`, never touches the database directly.
   - Department scope and caller identity are bound to server-side `ContextVar`, never exposed for the LLM to forge.

## 2. Roles and three-level document security matrix

| Role | Allowed departments | Max document level | Approval scope |
| :--- | :--- | :---: | :--- |
| `ROLE_ADMIN` | `["*"]` (company-wide) | L3 Confidential | All departments |
| `ROLE_OPS_MANAGER` | `["public", "ops_dept"]` | L2 Internal | Operations |
| `ROLE_FINANCE` | `["public", "finance_dept", "ops_dept"]` | L3 Confidential | Finance / Operations |
| `ROLE_RD` | `["public", "rd_dept"]` | L2 Internal | None |
| `ROLE_STAFF` | `["public"]` | L1 Public | None |

## 3. Cross-service security boundary (fail-closed)

- Java → Python / MCP calls always carry `X-Internal-Token` (constant-time comparison) and `X-Request-ID`.
- With `INTERNAL_API_TOKEN` enabled in production, Python `/api/v1/agent/stream` and `/internal/v1/agent/resume` reject unsigned direct calls with 401.
- Agent threads are namespaced by Java as `u:{username}:`; Python validates ownership again to prevent session hijacking.
