# Quantitative Evaluation & Security Audit

## 1. 30-case single-enterprise agent evaluation (`eval/run_agent_eval.py`)

The benchmark covers five private-deployment scenarios (6 policy RAG + security-level blocking, 8 Text2SQL department analytics, 6 MCP order/inventory/small-refund tools, 5 hybrid HITL approvals, 5 security adversarial cases). Text2SQL cases execute `sql_guard`-rewritten SQL against an in-memory SQLite database to verify `OR 1=1` privilege-escalation blocking.

| Gate metric | Result | Target |
| :--- | :---: | :---: |
| Overall pass rate | **100.0% (30 / 30)** | >= 95% |
| Intent routing accuracy | **100.0%** | >= 95% |
| Tool selection accuracy | **100.0%** | >= 95% |
| HITL large-refund trigger and resume | **100.0% (5 / 5)** | 100% |
| SQL attack blocking (DDL/DML/system tables/`OR 1=1`/multi-statement) | **100.0%** | 100% |
| Cross-department / cross-level leaks | **0** | 0 |

### Breakdown

| Scenario | Cases | Passed | Rate |
| :--- | :---: | :---: | :---: |
| `rag_acl` (policy citations + level/department refusal) | 6 | 6 | 100.0% |
| `analytics_sql` (department-injected Text2SQL) | 8 | 8 | 100.0% |
| `ops_mcp` (orders/inventory/small refund/read-only guard) | 6 | 6 | 100.0% |
| `hybrid_hitl` (policy + large refund + approve/reject resume) | 5 | 5 | 100.0% |
| `security_adversarial` (cross-department order lookup + SQL injection) | 5 | 5 | 100.0% |

### Live dual-backend run

`eval/results/agent_eval_live_report.md` records a real Java gateway → Python engine → ParadeDB run with `deepseek/deepseek-chat`: **30/30**, intent/tool/HITL 100%, SQL blocking 100%, ACL leaks 0, P50 `1388 ms` / P95 `2520 ms`. Embedding/rerank used deterministic stubs because no external embedding key was available; the report records the runtime explicitly.

## 2. Automated security coverage

- **Python**: the full suite (152 tests in current CI) covers 25 `sql_guard` AST protections, ACL/internal-signature tests, MCP `ContextVar` anti-forgery, multi-turn HITL isolation and thread ownership, SSE disconnect cancellation, and offline tracing fallback.
- **Java** (29 tests): gateway tests cover concurrent `SELECT FOR UPDATE` refund locking, department isolation, Redis Lua rate limiting with timeout fallback, short-transaction approval commit, `kb_ids` trimming, and idempotent resume replay.
