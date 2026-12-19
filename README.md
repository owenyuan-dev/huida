# Huida v2

> 简体中文: [README.zh-CN.md](./README.zh-CN.md) · Docs: https://owenyuan-dev.github.io/huida/

Huida is a single-enterprise private AI knowledge base and business copilot platform. It combines a Java business-governance gateway with a Python AI engine, then exposes the result through a Vue admin console, a Shadow DOM embeddable widget, and an MCP bridge.

## Why Huida

- **Private by design**: one deployment per enterprise, no SaaS tenant model. Department RBAC and L1/L2/L3 document security levels are enforced as SQL pre-filters before retrieval.
- **Dual-backend separation**: Spring Boot 4.2 WebFlux owns JWT/RBAC, rate limiting, audit, and business write transactions; FastAPI owns Hybrid RAG, Safe Text2SQL, and LangGraph HITL.
- **Embeddable**: one-line Shadow DOM widget, uni-app component, and `huida-cli` batch ingestion.
- **Air-gap ready**: switch to on-prem vLLM / Ollama through the `local_openai` provider without code changes.

## Language scope (v2 decision)

- The v2 admin console is **Simplified-Chinese-only**; no new business-page English translations are planned.
- Naive UI locale/date-locale infrastructure remains in place for future versions.
- Public widget and SDK language support is separate from full admin i18n.

## Quickstart

```bash
cp .env.example .env
# Configure model keys, or set LLM_PROVIDER=local_openai for on-prem inference
docker compose up -d --build
```

Default endpoints:
- Admin / copilot: `http://127.0.0.1:8088`
- Java gateway health: `http://127.0.0.1:8090/api/gateway/health`
- Python AI engine health: `http://127.0.0.1:8000/api/v1/health`

## Documentation

- [Repository docs index](./docs/README.md)
- [Quickstart (English)](https://owenyuan-dev.github.io/huida/guide/installation)
- [Architecture & Security](https://owenyuan-dev.github.io/huida/guide/architecture)
- [Container Deployment](https://owenyuan-dev.github.io/huida/guide/deployment)
- [Public Launch Runbook](https://owenyuan-dev.github.io/huida/guide/public-launch)
- [API Contract](https://owenyuan-dev.github.io/huida/api/spec)
- [Evaluation & Audit](https://owenyuan-dev.github.io/huida/report/audit)
- [简体中文文档](https://owenyuan-dev.github.io/huida/zh/)

## Verification

Latest verified evidence (2026-12-19):

- Python: **153 passed**, 67.66% line coverage; Ruff clean.
- Java: **29 passed** across JDK 17/21, including Prometheus endpoint and rate-limit metrics.
- Live Agent Eval: **30/30**, intent/tool/HITL/SQL-block **100%**, ACL leaks **0**, P50 `3296 ms` / P95 `12887 ms`; LLM `deepseek-v4.1-flash`, Embedding `qwen3.7-text-embedding`, Rerank `qwen3.7-text-rerank` (`eval/results/agent_eval_live_report.md`).
- Full-stack browser E2E: **14/14 passed** (auth, Admin BFF, approvals, reject compensation, knowledge, leads, eval, axe accessibility).

```bash
uv run ruff check src tests eval mcp_server
uv run pytest -q
mvn -f gateway-java/pom.xml test
pnpm -C web build
pnpm -C packages/widget build
```

## License

See [LICENSE](./LICENSE).
