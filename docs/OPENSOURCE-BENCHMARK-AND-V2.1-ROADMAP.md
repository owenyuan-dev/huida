# Huida Open-Source Benchmark Matrix & v2.1 Roadmap

> 简体中文: [OPENSOURCE-BENCHMARK-AND-V2.1-ROADMAP.zh-CN.md](./OPENSOURCE-BENCHMARK-AND-V2.1-ROADMAP.zh-CN.md)  
> **Positioning**: Single-enterprise, private-deployment AI knowledge base and business copilot platform (Java business governance + Python AI engine).  
> **Last calibrated**: 2026-12-19 (based on source audit at HEAD `801ad51`)  
> **Goal**: Close P0/P1 production gaps and deliver true LLM token streaming, live 30-case dual-backend agent evaluation, offline document parsing, and standard OIDC authentication.

---

## 1. Differentiation vs. Mainstream Open-Source Platforms

| Dimension | `Onyx` (ex-Danswer) | `RAGFlow` | `MaxKB` | **`Huida v2` Differentiation** |
| :--- | :--- | :--- | :--- | :--- |
| **Core Strength** | Broad SaaS connectors & ACL sync | DeepDoc layout parsing & chunk tuning | Low-friction Q&A app builder | **Physical separation of Java transactional governance & Python AI**: moves from Q&A to pessimistic-lock, HITL-approved business workflows |
| **Security & Isolation** | Connector-synced doc ACLs | KB-level team permissions | App/KB permissions | **Single-DB dual-layer hard isolation**: SQL pre-filtered `security_level <= N` + `sqlglot` AST `Paren`-wrapped department rewrite + `readonly_analyst` DB role |
| **Write Transaction Safety** | Non-transactional | Non-transactional | Light workflow hooks | **Java single source of writes**: `SELECT ... FOR UPDATE` with fixed lock order, post-commit async LangGraph resume, and idempotent `retry-resume` compensation |
| **Resource Footprint** | Heavy (Vespa + PG + Redis + workers) | Heavy (ES/Infinity + MinIO + MySQL + Redis) | Medium | **3-tier Compose profiles**: Full (4–6 GB) / Lite (2.5–3 GB) / RAG-Only (1.5–2 GB), ParadeDB single-DB hybrid search |
| **Embedding Ecosystem** | Web app focused | Web / API | iframe / JS embed | **Shadow DOM isolated UMD widget** + zero-dependency `@huida/sdk` + `uni-app` 6-platform plugin + `@huida/cli` bulk loader |

---

## 2. Recommended Open-Source References & Integration Boundaries

> **License policy**: Core repository stays **MIT**. Any AGPL tool is isolated as an external HTTP sidecar container—never copied into this repository.

| Area | Open-Source Reference | License | What to Adopt / Learn | What to Avoid |
| :--- | :--- | :---: | :--- | :--- |
| **Air-Gapped PDF Parsing** | **`docling-project/docling`** (primary) / `opendatalab/MinerU` (optional sidecar) | MIT / AGPL | Pluggable offline structured parser (tables/formulas/page metadata) when cloud `qwen-vl-ocr` is unavailable | Avoid hard GPU lock-in in core API; isolate `MinerU` via HTTP sidecar only |
| **Enterprise Identity** | **Spring Security OAuth2 + OIDC** (`Authentik` / `Keycloak` / WeCom / DingTalk) | Apache-2.0 / MIT | Replace hardcoded `RbacUserStore` accounts; map OIDC claims to `role`, `allowed_departments`, and `max_security_level` | Do not build a custom IAM/org-chart admin platform inside Huida |
| **Red-Teaming & Live Evals** | **`promptfoo/promptfoo`** | MIT | Declarative red-team suites (prompt injection, ACL leakage, SQL bypass variants) paired with `eval/run_agent_eval.py --mode live` | Keep offline/CI-only; do not bundle into runtime containers |
| **Cross-Service Observability** | **OpenTelemetry + Spring Boot Actuator + Prometheus** | Apache-2.0 | Standard distributed traces across Java WebFlux ↔ Python FastAPI + `/metrics` for latency, token spend, and refusal rates | Keep full Grafana/Tempo stack optional (`--profile observability`) |
| **Incremental Sync & Chunk Tuning** | **`onyx-dot-app/onyx`** & **`infiniflow/ragflow`** | MIT / Apache-2.0 | Hash-based incremental ingestion & UI chunk inspection/tuning for high-impact documents | Keep ParadeDB single-database simplicity |
| **Human Agent Handoff** | **`chatwoot/chatwoot`** | MIT | Omnichannel escalation state machine or optional external human inbox via Webhook | Do not rebuild a heavy multi-seat contact center |

---

## 3. Source-Audited v2.1 Execution Slices

### Slice V2.1-A: P0 Bug & Security Closure (Priority 1)

| ID | Source Anchor | Confirmed Gap | Planned Fix | Acceptance Criteria |
| :---: | :--- | :--- | :--- | :--- |
| **A1** | [PythonAiClient.java](../gateway-java/src/main/java/com/huida/gateway/integration/PythonAiClient.java) (L42–62) | `fetchAllKbs()` omits `X-Admin-Key` when calling `/api/v1/kbs`; in production with `ADMIN_API_KEY` set, 401 is swallowed to `[]`, silently disabling Agent RAG | Attach `X-Admin-Key` (or allow signed `X-Internal-Token` read access) and surface auth failures explicitly instead of silent empty fallback | Integration test & CI smoke verify Agent RAG returns citations with `ADMIN_API_KEY` enabled |
| **A2** | [mcp_server/server.py](../mcp_server/server.py) (L35–53) | `FastMCP` binds `127.0.0.1` (unreachable across Docker containers) and lacks HTTP auth / `ContextVar` injection middleware | Default `MCP_HOST=0.0.0.0` on internal Docker network only; add ASGI middleware validating `X-Internal-Token` and setting `McpCallerContext` | Cross-container MCP calls succeed; missing token returns 401; department isolation enforced end-to-end |
| **A3** | [RbacUserStore.java](../gateway-java/src/main/java/com/huida/gateway/security/RbacUserStore.java) (L23–31) & [GatewayProperties.java](../gateway-java/src/main/java/com/huida/gateway/config/GatewayProperties.java) | Hardcoded plaintext `"123456"` demo accounts lack a production fail-fast disable guard | Add `GATEWAY_ALLOW_DEMO_ACCOUNTS` (default `false` in `APP_ENV=production`) + pluggable DB/OIDC auth provider interface | Production boot blocks demo accounts unless explicitly overridden for isolated staging |
| **A4** | [web/nginx.conf](../web/nginx.conf) & [infra/Caddyfile](../infra/Caddyfile) | Edge reverse proxies forward `/gateway-api/internal/*` and `/rag-api/internal/*` | Explicitly return `403` at Nginx and Caddy for internal callback prefixes | Edge requests to `/internal/*` return `403` |

### Slice V2.1-B: Real LLM Synthesis, True Token Streaming & Live 30-Case Eval
1. **Wire real LLM synthesis & token streaming**: Inject an async streaming `synthesize_fn` in [lifespan.py](../src/huida/api/lifespan.py) and stream real model tokens in [service.py](../src/huida/agent/service.py) (replacing template concatenation + 48-char slicing), preserving `request.is_disconnected()` cancellation and offline template fallback.
2. **LLM routing fallback & multi-turn context**: Keep the deterministic rule fast-path in [router.py](../src/huida/agent/router.py), add structured LLM classification fallback for ambiguous queries, and carry bounded conversation history summaries in `AgentState`.
3. **Commit real Live 30-case baseline**: Run `uv run python eval/run_agent_eval.py --mode live` against real ParadeDB + Java `:8090` + Python `:8000` + live LLM and commit `eval/results/agent_eval_live_report.md`.
4. **Close requester-side HITL feedback loop**: Expose `GET /api/gateway/agent/threads/{threadId}` (scoped to requester/approver) so non-approver staff see final resumed answers after manager approval.

### Slice V2.1-C: Production Reliability, Contract Hygiene & Observability
1. **Fix async event-loop violation**: Migrate [public_guard.py](../src/huida/api/public_guard.py) from sync `redis.Redis` to `redis.asyncio`.
2. **Ingestion crash recovery**: Add startup recovery for stuck `processing` documents left by container restarts (or lightweight PG job polling).
3. **Contract & dependency cleanup**: Consume generated `web/src/api/openapi.d.ts` types in `web/src/api/rag.ts` and `agent.ts`; remove template metadata from `web/package.json` and unused dependencies (`langchain-mcp-adapters`, `langchain-openai`, `mcp_server` `psycopg`); externalize widget `suggested_questions`.
4. **Baseline metrics & offline OCR interface**: Expose Spring Actuator/Prometheus + Python `/metrics`, and define the offline `Docling` parser adapter contract in `src/huida/providers/ocr.py`.

---

## 4. Open-Source Evidence Checklist (Post-v2.1)

Once Slices V2.1-A/B/C ship, Huida's public technical proof consists of five reproducible pillars:
1. **Zero-trust dual-backend isolation** (Java transactional writes + edge `/internal/*` blocking + production auth guard).
2. **Database-level security depth** (ParadeDB pre-filtered ACL + `sqlglot` AST rewrite + `readonly_analyst` + real `EXPLAIN (ANALYZE, BUFFERS)` benchmarks).
3. **Dual quantitative eval evidence** (40-case cross-vendor RAG ablation + **30-case live dual-backend Agent report**).
4. **Full-stack CI quality gates** (Java concurrency lock tests + Python coverage gate + Docker Compose Playwright E2E).
5. **Deployment elasticity** (`rag-only` 1.5–2 GB / `lite` 2.5–3 GB / full 4–6 GB) plus Shadow DOM embedding and optional sidecar integration with external workspaces.
