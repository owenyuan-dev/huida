# Private Deployment & Quickstart

Huida v2 ships as a single-enterprise private stack (`ParadeDB + Redis + Java Gateway + Python AI Engine + FastMCP + Vue Nginx`).

## 1. Prerequisites

- Docker & Docker Compose v2
- Optional local dev toolchain: Python 3.12 (`uv`), JDK 17/21 (`mvn`), Node.js 22 (`pnpm`)

## 2. Start Full Stack with Docker Compose

```bash
cp .env.example .env
# Edit .env: configure cloud LLM keys OR set LLM_PROVIDER=local_openai for on-prem vLLM/Ollama
docker compose up -d --build
```

Default endpoints:
- **Web Admin & Copilot UI**: `http://127.0.0.1:8088`
- **Java Business Gateway**: `http://127.0.0.1:8090/api/gateway/health`
- **Python AI Engine**: `http://127.0.0.1:8000/api/v1/health`

## 3. Switch to Air-Gapped On-Prem Models (vLLM / Ollama)

```env
LLM_PROVIDER=local_openai
EMBEDDING_PROVIDER=local_openai
LOCAL_OPENAI_BASE_URL=http://ollama:11434/v1
LOCAL_OPENAI_LLM_MODEL=qwen2.5:14b
LOCAL_OPENAI_EMBEDDING_MODEL=bge-m3
```

Next: read the [Architecture & Security Whitepaper](./architecture), the [Container Deployment Guide](./deployment), or the [Public Launch Runbook](./public-launch).
