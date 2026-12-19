# Wave 1 审查记录（P0 安全与生产护栏）

> 审查时间：2026-12-19
> 审查范围：HU-10 / HU-11 / HU-12 / HU-13 / HU-14
> 结论：**PASS**，满足 G1 退出门禁

## 1. 任务实现与证据

| 任务 | 实现 | 验收证据 |
| :--- | :--- | :--- |
| **HU-10** | `PythonAiClient.fetchAllKbs()` 注入 `X-Admin-Key`；401/403 记录 error 级日志；RagProxy 删除重复 KB 缓存实现，统一复用 `PythonAiClient`；Agent 在授权 KB 交集为空时 Fail-Closed 返回 403 | `PythonAiClientTests` 验证请求头携带 Admin Key；`ApprovalWorkflowTests.agentStreamRejectsWhenAuthorizedKbIntersectionIsEmpty` 验证空交集不再静默下推 |
| **HU-11** | MCP 监听地址/端口/路径可配置（Docker 内 `0.0.0.0:8020`）；新增 `InternalTokenMiddleware` 校验 `X-Internal-Token`；从 `X-Allowed-Departments`/`X-User-Id`/`X-Request-ID`/`X-Thread-Id` 注入 `ContextVar` 并在请求结束 reset；新增公开 `/health` | `test_mcp_server.py` 覆盖缺失/错误 Token 401、未配置 Token 503、健康检查豁免、部门上下文隔离；容器联调见下 |
| **HU-12** | `APP_ENV=production` 时 `RbacUserStore` 无条件禁用内置演示账号（即使显式打开开关）；开发环境可用 `GATEWAY_DEMO_ACCOUNTS_ENABLED=false` 关闭 | `RbacUserStoreTests` 覆盖开发默认可用、生产强制拒绝、开发显式关闭 |
| **HU-13** | Nginx 对 `/internal/`、`/rag-api/internal/*`、`/gateway-api/internal/*` 返回 403；Caddy（infra 与 rag-only）使用 `path_regexp` 命中 `/internal/*` 返回 403；`check_public_launch.py` 增加静态断言 | `nginx -t`、`caddy validate` 通过；`scripts/check_public_launch.py` 通过 |
| **HU-14** | Java 生产启动硬校验：JWT 默认/短密钥、默认/短 `INTERNAL_API_TOKEN`、缺失/短 `ADMIN_API_KEY` 直接失败；Python `validate_production()` 已有默认口令/CORS/密钥校验并补测试 | `GatewayPropertiesTests` 5 个用例；`test_config_production.py` 7 个用例 |

## 2. 门禁结果

| 门禁 | 结果 |
| :--- | :--- |
| `uv run ruff check src tests eval mcp_server` | ✅ All checks passed |
| `uv run pytest --cov=huida --cov-fail-under=60` | ✅ 133 passed，覆盖率 67.06% |
| `mvn -f gateway-java/pom.xml test` | ✅ BUILD SUCCESS |
| `pnpm --dir web type-check` / `build` | ✅ 通过，built in 16.45s |
| `docker compose config` | ✅ 通过 |
| `nginx -t` | ✅ syntax is ok |
| `caddy validate` | ✅ Valid configuration |
| `python3 scripts/check_public_launch.py` | ✅ 公网上线资产校验通过 |

## 3. MCP 跨容器联调

使用 `huida-api:entrypoint` 镜像挂载当前 `mcp_server`/`src`，在独立 Docker 网络中启动 `huida-mcp-wave1`，从另一容器访问：

| 请求 | 结果 |
| :--- | :--- |
| `GET http://huida-mcp-wave1:8020/health` | `200` |
| `POST /mcp` 无 `X-Internal-Token` | `401` |
| `POST /mcp` 带正确 `X-Internal-Token` + MCP initialize | `200` |

证明 MCP 已从容器内 `127.0.0.1` 改为跨容器可达，且未签名请求被拒绝。

## 4. 审查备注

- 全栈浏览器 E2E 未在本地重复启动；基线 CI run `50432037880` 已覆盖，Wave 1 提交后由 GitHub Actions 复验。
- 未引入新依赖或新数据库结构变更。
- `HU-13` 的 Caddy 规则同时覆盖 `deploy/rag-only/Caddyfile`，避免 RAG-Only 部署绕过边缘阻断。
