# 测试环境、本地端口与评测入口（Huida）

> 本文件入 Git，严禁写入真实生产密码或 API Key；本地密钥统一放根目录 `.env`（已 `.gitignore`）。

## 1. 本地服务与端口地图

| 服务 | 本地地址 | 端口 | 启动方式 |
| :--- | :--- | :---: | :--- |
| **Python AI 引擎 (`src/huida/`)** | `http://127.0.0.1:8000` | `8000` | `uv run uvicorn huida.api.main:app --reload --port 8000` |
| **FastMCP 业务服务 (`mcp_server/server.py`)** | `http://127.0.0.1:8020` | `8020` | `uv run python mcp_server/server.py` |
| **Vue 3 管理后台 (`web/`)** | `http://localhost:8088` | `8088` | `pnpm --dir web dev` |
| **Java WebFlux 网关 (`gateway-java/`)** | `http://127.0.0.1:8090` | `8090` | `mvn -f gateway-java/pom.xml spring-boot:run` |
| **ParadeDB / PostgreSQL + Redis** | `127.0.0.1` | `5433` / `6379` | `docker compose -f infra/docker-compose.yml up -d` |

## 2. 分层验证入口

- **L1/L2 Python 单元与安全测试**：`uv run pytest`（重点覆盖 `tests/test_sql_guard.py`、`tests/test_review_hardening.py`、`tests/test_eval_metrics.py`）
- **AI 效果评测回归**：`uv run python eval/run_ablation.py`（使用 `eval/golden_set.jsonl` 与 `eval/agent_eval_cases.jsonl`）
- **前端构建与类型校验**：`pnpm --dir web type-check` 与 `pnpm --dir packages/widget build`
- **交互式页面验收**：运行 `/dev-test`（`verify` 模式）或委派 `qa-verifier`，核验 `web/` 控制台零报错与 `packages/widget/` Shadow DOM 样式无泄漏。
