# Repository Structure

```text
huida/
├── gateway-java/                # Spring Boot 4.2 WebFlux business-governance core (:8090)
│   ├── src/main/java/com/huida/gateway/
│   │   ├── biz/                 # BizRepository + RefundService (SELECT FOR UPDATE)
│   │   ├── controller/          # Auth / RagProxy / AgentProxy / Approval / InternalBiz
│   │   ├── filter/              # RequestTraceFilter (X-Request-ID)
│   │   ├── integration/         # PythonAiClient (zero-buffer SSE + resume callback)
│   │   └── security/            # JwtService + RbacUserStore + Reactive Redis Lua limiter
│   └── Dockerfile               # Multi-stage non-root JRE 21 image
├── src/huida/                   # Python 3.12 FastAPI AI engine (:8000)
│   ├── agent/                   # LangGraph state machine, router, nodes, HITL, Java client
│   ├── api/                     # FastAPI routers, Agent SSE, fail-closed auth middleware
│   ├── db/                      # schema.sql, agent_biz_schema.sql, repositories
│   ├── generation/              # Cited QA and semantic cache
│   ├── observability/           # Structured redacted logs + offline-friendly Langfuse
│   ├── providers/               # Multi-cloud and local_openai (vLLM/Ollama) abstraction
│   ├── retrieval/               # Hybrid RAG (dense + ParadeDB BM25 + RRF + rerank + ACL)
│   └── text2sql/                # sqlglot AST guard + readonly_analyst executor
├── mcp_server/                  # FastMCP async httpx bridge (:8020, no direct DB)
├── web/                         # Vue 3 + Naive UI admin, copilot and approval workbench
├── packages/
│   ├── sdk/                     # @huida/sdk cross-platform streaming SDK
│   ├── widget/                  # @huida/widget Shadow DOM embeddable widget
│   ├── cli/                     # @huida/cli batch ingestion CLI
│   └── uni_modules/huida-chat/  # Mini-program / uni-app component
├── eval/                        # RAG ablation and 30-case agent safety evaluation
├── docs-site/                   # VitePress documentation site
├── Dockerfile.api               # Multi-stage non-root Python image
└── docker-compose.yml           # Default dual-backend private deployment
```
