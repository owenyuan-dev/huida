# Cross-Service API Contract

## 1. Java business gateway (public entry `:8090` / Nginx `/gateway-api/`)

| Method | Path | Auth | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/gateway/health` | Public | Gateway and downstream AI engine health probe |
| `POST` | `/api/gateway/auth/login` | Public | Exchange credentials for JWT + department/level/approval profile |
| `GET` | `/api/gateway/auth/me` | Bearer JWT | Current authenticated employee principal |
| `POST` | `/api/gateway/agent/stream` | Bearer JWT | Rate limit + `kb_ids` department trimming + `u:{user}:` thread isolation + zero-buffer SSE |
| `GET` | `/api/gateway/approvals` | Manager/admin JWT | Department or global approval tasks (`limit <= 100`) |
| `POST` | `/api/gateway/approvals/{id}/resolve` | Manager/admin JWT | Short `FOR UPDATE` transaction, then resume Python session |
| `POST` | `/api/gateway/approvals/{id}/retry-resume` | Manager/admin JWT | Idempotent replay of a previously approved resume callback |

## 2. Internal signed boundary (`X-Internal-Token` required)

| Direction | Method | Path | Responsibility |
| :--- | :--- | :--- | :--- |
| Python / MCP → Java | `GET` | `/internal/v1/orders/{orderNo}` | Order lookup with `X-Allowed-Departments` enforcement |
| Python / MCP → Java | `GET` | `/internal/v1/products/inventory` | Department-scoped inventory lookup |
| Python / MCP → Java | `POST` | `/internal/v1/refunds/draft` | Pessimistic-lock refund draft (`<200` direct, `>=200` approval) |
| Java → Python | `POST` | `/internal/v1/agent/resume` | Resume LangGraph `Command(resume)` with `thread_id` + `approval_id` |

## 3. Python AI engine (`:8000` / Nginx `/rag-api/`)

| Method | Path | Description |
| :--- | :--- | :--- |
| `GET` | `/api/v1/health` | Model providers, BM25 backend, checkpointer status |
| `GET / POST` | `/api/v1/kbs` | List or create knowledge bases (bound to `department_code`) |
| `POST` | `/api/v1/documents/upload` | Upload a document (`security_level=1|2|3`, `parse_engine`, `chunk_strategy`, optional `source_url`) |
| `GET` | `/api/v1/documents` | List documents (admin or internal token) |
| `POST` | `/api/v1/debug/retrieve` | Hybrid RAG debug with stage-by-stage scores |
| `POST` | `/api/v1/chat/stream` | Cited QA SSE (client disconnect cancellation) |
| `POST` | `/api/v1/agent/stream` | LangGraph multi-agent SSE (fail-closed signature check) |
| `POST` | `/api/v1/contact` | Public contact form with recent transcript, AI triage, Telegram notify |
| `GET / PATCH` | `/api/v1/contact` | Admin list / status update for contact leads |
