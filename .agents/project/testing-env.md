# 测试环境、本地端口与评测入口（Huida）

> 最后校准：2026-12-13
> 本文件入 Git，严禁写入真实生产密码或云端 API Key；本地密钥统一放根目录 `.env`（已 `.gitignore`）。

## 1. 本地服务与端口地图

| 服务 | 本地地址 | 端口 | 启动方式 |
| :--- | :--- | :---: | :--- |
| **ParadeDB / PostgreSQL + Redis** | `127.0.0.1` | `5433` / `6379` | `docker compose up -d paradedb redis` |
| **Python AI 引擎 (`src/huida/`)** | `http://127.0.0.1:8000` | `8000` | `uv run uvicorn huida.api.main:app --reload --port 8000` |
| **FastMCP 业务服务 (`mcp_server/server.py`)** | `http://127.0.0.1:8020` | `8020` | `uv run python mcp_server/server.py` |
| **Java WebFlux 网关 (`gateway-java/`)** | `http://127.0.0.1:8090` | `8090`（宿主机冲突时用 `8091`） | `mvn -f gateway-java/pom.xml spring-boot:run`（冲突时加 `-Dspring-boot.run.arguments="--server.address=127.0.0.1 --server.port=8091"`） |
| **Vue 3 管理后台（开发态 `web/`）** | `http://127.0.0.1:8001` | `8001` | `cd web && ./node_modules/.bin/vite --port 8001`（或 `pnpm --dir web dev`） |
| **Nginx 全栈入口（Docker 生产态）** | `http://127.0.0.1:8088` | `8088` | `docker compose up -d --build` |

> **端口冲突备注**：若本机宿主机 Nginx 占用了 IPv4 `:8090`，本地联调时可将 Java 网关改绑 `127.0.0.1:8091`，并同步对齐 `.env` 中的 `JAVA_GATEWAY_URL` 与 `web/.env.development` 中的 `VITE_GATEWAY_PROXY_TARGET`（容器内拓扑仍固定为 `gateway:8090`）。

## 2. 本地开发演示 RBAC 账号矩阵（仅非生产环境）

> 以下账号仅用于本地 `dev` 环境权限与审批联调（详见 `gateway-java/` 开发态种子配置，生产环境必须通过环境变量替换或对接企业 SSO/LDAP）。

| 用户名 | 角色 | 可访问部门 | 最高文档密级 | 审批权限 |
| :--- | :--- | :--- | :---: | :---: |
| `admin` | `ROLE_ADMIN` | `*`（全企业） | `L3`（机密） | ✅ |
| `ops_manager` | `ROLE_OPS_MANAGER` | `ops_dept`、`public` | `L2`（部门内部） | ✅ |
| `rd_user` | `ROLE_RD` | `rd_dept`、`public` | `L2`（部门内部） | ❌ |
| `staff` | `ROLE_STAFF` | `public` | `L1`（公开） | ❌ |

## 3. 分层验证入口

- **L1/L2 Python 单元与安全测试**：`uv run pytest`（重点覆盖 `tests/test_sql_guard.py`、`tests/test_acl_and_governance.py`、`tests/test_agent_hitl.py`、`tests/test_mcp_server.py`、`tests/test_cross_service_contract.py`、`tests/test_review_hardening.py`、`tests/test_eval_metrics.py`）
- **L2 Java 网关单测**：`mvn -f gateway-java/pom.xml -B test`
- **AI 效果与安全评测回归**：
  - 30 条单企业 Agent 评测：`uv run python eval/run_agent_eval.py --mode mock`（使用 `eval/agent_eval_cases.jsonl`）
  - Hybrid RAG 消融实验：`uv run python eval/run_ablation.py`（使用 `eval/golden_set.jsonl`）
- **前端、挂件、CLI 与文档构建**：`web/`（`vue-tsc` + `vite build`）、`packages/widget/`（`pnpm --dir packages/widget build`）、`packages/cli/`（`pnpm --dir packages/cli build`）、`docs-site/`（`pnpm --dir docs-site build`）
- **交互式浏览器验收**：运行 `/dev-test`（`verify` 模式）或委派 `qa-verifier`，核验 `1440x900` 与 `390x844` 双视口零横向溢出、Console 0 报错、核心 API 全 HTTP 200 与 Shadow DOM 样式无泄漏。
