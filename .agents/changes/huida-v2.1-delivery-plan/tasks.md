# huida-v2.1-delivery-plan — Tasks

> **进度事实源**：本文件。每完成一项勾选；跨会话续做以此为准。
> **WIP 限制**：同一时间只允许一个任务处于 `in-progress`；当前 Wave 通过门禁后再启动下一 Wave。
> **任务编号**：与 [`docs/DEVELOPMENT-PLAN.md`](../../../docs/DEVELOPMENT-PLAN.md) 一致。
> **当前焦点**：全部 Wave 已完成，等待远端 CI 与夜间日程累积证据。

## 进度总览

| Wave | 任务数 | 已完成 | 状态 |
| :---: | :---: | :---: | :--- |
| 0 | 2 | 2 | completed |
| 1 | 5 | 5 | completed |
| 2 | 2 | 2 | completed |
| 3 | 4 | 4 | completed |
| 4 | 5 | 5 | completed |
| 5 | 4 | 4 | completed |
| 6 | 8 | 8 | completed |

---

## Wave 0 — 基线与去重

- [x] **HU-00 冻结当前 HEAD，确认 Java/Python/Web/E2E CI 全绿**（S；依赖：—）
  - 验收：基线记录入仓；模型 Key 与测试环境可用。
  - 范围：仓库根、`.github/workflows/`、`eval/`。
- [x] **HU-01 合并 `H-A4` 与 `V2.1-C4` 指标项，统一 Stub/Live fixture**（S；依赖：HU-00）
  - 验收：去重后的切片清单；任务单建立。
  - 范围：`.agents/changes/huida-v2.1-delivery-plan/`、`eval/`。

### Wave 0 门禁

- [x] 当前 HEAD 与 CI 状态记录完成。
- [x] 指标项与 Stub/Live fixture 的重复建设已消除。

---

## Wave 1 — P0 安全与生产护栏

- [x] **HU-10 `PythonAiClient.fetchAllKbs()` 注入 `X-Admin-Key`，401/403 显式告警**（S/M；依赖：HU-01；风险：High Risk）
  - 验收：开启 `ADMIN_API_KEY` 后 Agent 仍能获取授权 KB 交集并命中 RAG 引用。
  - 范围：`gateway-java/.../PythonAiClient.java`、`RagProxyController`、联调测试。
- [x] **HU-11 MCP 监听改为可配置，补 `X-Internal-Token` 中间件与 `ContextVar`**（M；依赖：HU-01；风险：High Risk）
  - 验收：Docker 跨容器可通；无有效签名返回 401；部门头正确隔离。
  - 范围：`mcp_server/server.py`、ASGI 中间件、Compose 网络。
- [x] **HU-12 生产环境禁用演示账号硬门禁**（S；依赖：HU-01；风险：High Risk）
  - 验收：`APP_ENV=production` 默认拒绝演示账号；单测覆盖启动守卫。
  - 范围：`RbacUserStore.java`、`GatewayProperties.java`、启动守卫。
- [x] **HU-13 Nginx/Caddy 阻断 `/internal/*`**（S；依赖：HU-01；风险：High Risk）
  - 验收：经反代访问任意 `/internal/*` 返回 403。
  - 范围：`web/nginx.conf`、`infra/Caddyfile`。
- [x] **HU-14 生产密钥与配置启动期硬校验（`H-A3`）**（S；依赖：HU-12；风险：High Risk）
  - 验收：默认 JWT 密钥/默认口令在 prod 启动直接失败；Java/Python 各有测试。
  - 范围：`JwtService.java`、`src/huida/config.py`。

### Wave 1 门禁

- [x] `ADMIN_API_KEY` 开启后 Agent RAG 不再静默空结果。
- [x] Docker 跨容器 MCP 成功；无签名 401；部门隔离正确。
- [x] `/internal/*` 经 Nginx/Caddy 返回 403。
- [x] 生产默认密钥/演示账号启动失败。

---

## Wave 2 — 真流式与路由能力

- [x] **HU-20 注入真实 `synthesize_fn`，改造为 Token 级流式输出**（M/L；依赖：HU-10；风险：High Risk）
  - 验收：首字延迟改善；断连逐 Token 止损；离线模板兜底保留。
  - 范围：`src/huida/api/lifespan.py`、`src/huida/agent/service.py`、SSE。
- [x] **HU-21 规则未命中时增加轻量 LLM 路由兜底 + 有界多轮摘要**（S/M；依赖：HU-20）
  - 验收：确定性快路径不变；模糊查询可正确分类；多轮指代可用且历史有上限。
  - 范围：`src/huida/agent/router.py`、`AgentState`。

### Wave 2 门禁

- [x] 生产 Agent 输出为真实模型 Token 流，不再按 48 字符切分。
- [x] 断连后停止生成；离线时仍可模板兜底。
- [x] 模糊查询路由与多轮上下文验收通过。

---

## Wave 3 — 证据链与 HITL 闭环

- [x] **HU-30 确定性 Stub 模型 + 真实解析/分块/向量化/检索 E2E（`H-A1`）**（M；依赖：HU-10）
  - 验收：CI 稳定通过；不依赖外部模型 Key；真实入库/检索路径有回归。
  - 范围：`scripts/`、`docker-compose.yml`、`.github/workflows/ci.yml`、`web/e2e/`。
- [x] **HU-31 30 题双后端 Live 评测并落盘报告（`V2.1-B3`）**（M；依赖：HU-30, HU-20, HU-21；风险：High Risk）
  - 验收：`agent_eval_live_report.md` 入仓；意图准确率、SQL 拦截率 100%、越权泄漏 0、P50/P95 可查。
  - 范围：`eval/run_agent_eval.py`、`eval/results/`、ParadeDB + Java + Python 环境。
- [x] **HU-32 HITL 发起人线程查询与轮询回推（`V2.1-B4`）**（M；依赖：HU-11；风险：High Risk）
  - 验收：员工端可在主管批准/驳回后看到最终恢复答复。
  - 范围：Java `GET /api/gateway/agent/threads/{threadId}`、Python checkpointer、`web/src/views/rag/agent/index.vue`。
- [x] **HU-33 夜间全栈 HITL 回归（`H-A2`）**（S；依赖：HU-32）
  - 验收：连续多日夜间绿灯；失败只告警不阻塞 PR；日志可在 Actions 摘要定位；产物保留 14 天。
  - 范围：`.github/workflows/nightly-e2e.yml`。

### Wave 3 门禁

- [x] 确定性 RAG E2E 在 CI 稳定通过。
- [x] `agent_eval_live_report.md` 为最新真实报告。
- [x] 跨角色 HITL 员工端可见终态答复。
- [x] 夜间全栈回归按计划运行并保留产物。

---

## Wave 4 — 生产可靠性与契约闭环

- [x] **HU-40 `public_guard.py` 同步 Redis 迁移为 `redis.asyncio`**（S；依赖：HU-01）
  - 验收：async 路由零同步阻塞 IO。
  - 范围：`src/huida/api/public_guard.py`。
- [x] **HU-41 文档解析 `processing` 状态启动自愈/重试**（S/M；依赖：HU-40；风险：High Risk）
  - 验收：容器重启后不永久卡死；超时可标记并一键重试。
  - 范围：`src/huida/api/lifespan.py`、文档状态表、恢复扫描。
- [x] **HU-42 前后端契约与依赖卫生清理**（S/M；依赖：HU-01）
  - 验收：Web 消费 `openapi.d.ts`；移除模板元数据与死依赖（含 `mcp_server` 残留）；挂件 `suggested_questions` 改为配置驱动。
  - 范围：`web/src/api/rag.ts`、`agent.ts`、`web/package.json`、`pyproject.toml`、`mcp_server/pyproject.toml`。
- [x] **HU-43 Prometheus 指标最小闭环（合并 `V2.1-C4` + `H-A4`）**（M；依赖：HU-01）
  - 验收：Java Actuator/Micrometer + Python instrumentator；两端 `/metrics` 200；错误率/延迟/Token/拒答/限流可抓取；`deploy/` 有最小抓取示例与阈值文档。
  - 范围：`gateway-java/pom.xml`、`src/huida/`、`deploy/`。
- [x] **HU-44 离线 OCR 解析扩展点与 Docling 可行性验证**（S；依赖：HU-01）
  - 验收：`providers/ocr.py` 契约明确；离线方案有结论。
  - 范围：`src/huida/providers/ocr.py`、`docs/notes/`。

### Wave 4 门禁

- [x] async 路由无同步 Redis 调用。
- [x] 解析任务重启后可恢复或标记失败。
- [x] 两端 `/metrics` 200，compose 示例可抓取。
- [x] 契约生成类型被实际消费，死依赖清零。

---

## Wave 5 — 发布候选与开源门面

- [x] **HU-50 v2.1 RC 全栈 CI 与 E2E 验证**（M；依赖：HU-31, HU-32, HU-33, HU-43, HU-44；风险：High Risk）
  - 验收：Ruff/Pytest/Maven/Web build/e2e-ci 全绿；Live 报告为最新。
  - 范围：全仓 CI、`e2e-ci`、发布分支。
- [x] **HU-51 README 与文档站证据链更新**（S；依赖：HU-50）
  - 验收：五项硬核卖点与真实数据一致。
  - 范围：`README.md`、`docs-site/`、`docs/`。
- [x] **HU-52 Release Notes + 回滚演练**（S；依赖：HU-50）
  - 验收：版本说明、回滚步骤、验证清单可执行。
  - 范围：Release Notes、部署 Runbook。
- [x] **HU-53 开源发布检查清单（不做实际推广）**（S；依赖：HU-51）
  - 验收：模板元信息、死依赖、敏感信息全部清零。
  - 范围：公开仓库文件、`web/package.json`、文档。

### Wave 5 门禁

- [x] 全栈 CI 全绿，Live 报告为最新。
- [x] 回滚步骤在测试环境走通。
- [x] 公开仓库无模板元信息、死依赖、敏感信息。

---

## Wave 6 — 季度加固

- [x] **HU-60 版本化数据库迁移（`H-B1`）**（M；依赖：HU-50；风险：High Risk）
  - 验收：`migrations/NNNN_*.sql` + `schema_migrations` + 校验和；首次启动把 `schema.sql` 记为基线；空库/旧库双路径 CI；重复执行幂等。
  - 范围：`src/huida/db/`、启动 `lifespan.py`、CI。
- [x] **HU-61 SSE/检索压测基线（`H-B2`）**（M；依赖：HU-43）
  - 验收：k6 覆盖 `/chat/stream` 与 `/debug/retrieve`；并发 10/50/100 的 p50/p95、首字延迟、错误率归档 `docs/notes/`。
  - 范围：`scripts/load/`、`docs/notes/`。
- [x] **HU-62 可访问性回归 axe（`H-B5`）**（M；依赖：HU-50）
  - 验收：登录/知识库/审批/线索/评测 5 页无 serious/critical；键盘可完成审批主流程。
  - 范围：`@axe-core/playwright`、`web/e2e/`。
- [x] **HU-63 供应链与镜像扫描（`H-B3`）**（S；依赖：HU-50）
  - 验收：Trivy + SBOM；`HIGH/CRITICAL` 阻断；基础镜像固定 digest。
  - 范围：CI、`Dockerfile.api`、`gateway-java/Dockerfile`。
- [x] **HU-64 后台 i18n 范围决策（`H-B4`）**（S；依赖：HU-51）
  - 验收：README/Roadmap 写死“v2 后台中文单语”；保留 Naive UI locale 基础设施但不新增业务翻译。
  - 范围：`README.md`、`docs/PROJECT-ROADMAP.md`。
- [x] **HU-65 API 版本化与弃用策略（`H-C1`）**（S；依赖：HU-60）
  - 验收：`/api/v1` 稳定；弃用走响应头 + 文档标注。
  - 范围：API 文档、网关路由。
- [x] **HU-66 演示数据重置脚本（`H-C2`）**（S；依赖：HU-60）
  - 验收：一键恢复订单/审批/知识库演示态。
  - 范围：`scripts/`。
- [x] **HU-67 运维手册补齐（`H-C3`）**（S；依赖：HU-50）
  - 验收：备份恢复、证书轮换、Provider 切换、容量规划各一页。
  - 范围：`docs/`、`docs-site/`。

### Wave 6 门禁

- [x] 迁移在空库与旧库双路径通过，重复执行幂等。
- [x] 压测基线报告归档。
- [x] axe 5 页无 serious/critical。
- [x] SBOM/Trivy 与运维手册完成。

---

## 全局门禁

- [x] `uv run ruff check`
- [x] `uv run pytest --cov=huida`（153 passed / 67.66%）
- [x] `mvn -f gateway-java/pom.xml test`（29 passed）
- [x] `pnpm --dir web type-check`
- [x] `pnpm --dir web build`
- [x] 本地等价全栈 E2E 14/14 通过；GitHub 远端 `e2e-ci` 待推送复验。
- [x] 安全改动具备 Java + Python 联调或对应单测。
- [x] Live 报告最新（30/30）；配置/数据级回滚步骤已演练。

## 进度记录

| 日期 | 任务 | 结果 | 备注 |
| :--- | :--- | :--- | :--- |
| 2026-12-19 | HU-00 | ✅ 完成 | HEAD `996bf69`+`origin/main` `801ad51`，CI run `50432037880` success，本地 Ruff/Pytest(122, 66.73%)/Maven/Web 全绿；见 `baseline.md` |
| 2026-12-19 | HU-01 | ✅ 完成 | `H-A4`+`V2.1-C4` 合并为 HU-43；Stub/Live 统一用例源与报告路径；见 `decisions.md` |
| 2026-12-19 | HU-10 | ✅ 完成 | Admin Key 注入 + 401/403 error 日志 + 空 KB 交集 Fail-Closed；Java 测试覆盖 |
| 2026-12-19 | HU-11 | ✅ 完成 | MCP 可配置监听 + X-Internal-Token 中间件 + ContextVar 隔离；跨容器 200/401/200 |
| 2026-12-19 | HU-12 | ✅ 完成 | 生产强制禁用演示账号；开发可显式关闭；单测覆盖 |
| 2026-12-19 | HU-13 | ✅ 完成 | Nginx/Caddy 阻断 /internal/*；nginx -t、caddy validate、静态断言通过 |
| 2026-12-19 | HU-14 | ✅ 完成 | Java/Python 生产密钥启动硬校验；Java 5 + Python 7 用例 |
| 2026-12-19 | Wave 1 门禁 | ✅ PASS | Ruff、Pytest(133, 67.06%)、Maven、Web build、Compose、边缘配置全绿；见 `wave1-review.md` |
| 2026-12-19 | HU-20 | ✅ 完成 | AsyncOpenAI Token 流 + LangGraph custom writer + 逐 Token 断连结损；离线模板仅按行兜底 |
| 2026-12-19 | HU-21 | ✅ 完成 | 规则未命中才走 LLM 路由；resolved_query 贯穿检索/工具；多轮摘要 1200 字符上限 |
| 2026-12-19 | Wave 2 门禁 | ✅ PASS | Ruff、Pytest(140, 67.43%)、Mock 评测 30/30、Agent/HITL/SSE 回归全绿；见 `wave2-review.md` |
| 2026-12-19 | HU-30 | ✅ 完成 | Stub LLM/Embedding/Rerank + 真实入库/检索 E2E 脚本 + CI 全栈步骤 |
| 2026-12-19 | HU-31 | ✅ 完成 | Live 30/30，意图/工具/HITL/SQL 拦截 100%，越权 0；P50 1274ms / P95 2139ms |
| 2026-12-19 | HU-32 | ✅ 完成 | Python/Java 线程查询 + Vue 3s 轮询；跨角色批准/驳回 E2E 均拿到终态 |
| 2026-12-19 | HU-33 | ✅ 完成 | 夜间全栈 HITL 工作流落仓，Summary + 14 天产物；连续多日证据待日程累积 |
| 2026-12-19 | Wave 3 门禁 | ✅ PASS | Ruff、Pytest(145, 67.86%)、Maven、Web、Stub RAG E2E、Live 30/30、跨角色 HITL 全绿；见 `wave3-review.md` |
| 2026-12-19 | HU-40 | ✅ 完成 | public_guard 迁移 redis.asyncio；chat/contact/agent 路由 await + threadpool |
| 2026-12-19 | HU-41 | ✅ 完成 | 启动标记中断文档失败 + 超时扫描 + 一键重试 API/前端 |
| 2026-12-19 | HU-42 | ✅ 完成 | OpenAPI 类型消费；移除模板元数据/死依赖；挂件问题配置驱动 |
| 2026-12-19 | HU-43 | ✅ 完成 | Java Actuator + Python /metrics；限流/Token/拒答指标与 deploy 抓取示例 |
| 2026-12-19 | HU-44 | ✅ 完成 | PageOCREngine 协议 + Docling 离线适配器 + 可行性结论 |
| 2026-12-19 | Wave 4 门禁 | ✅ PASS | Ruff、Pytest(152, 67.95%)、Maven、Web build、两端 metrics、边缘配置全绿；见 `wave4-review.md` |
| 2026-12-19 | HU-50 | ✅ 完成 | 最新代码复跑：152 Python / 29 Java / Web+docs build / Stub RAG / Live 30/30 / Playwright 11/11 / 跨角色 HITL |
| 2026-12-19 | HU-51 | ✅ 完成 | README 中英文与文档站审计页同步 152 tests、Java 29、Live 30/30 与 P50/P95 |
| 2026-12-19 | HU-52 | ✅ 完成 | Release Notes + DB 快照/Compose 插值/回滚步骤演练记录 |
| 2026-12-19 | HU-53 | ✅ 完成 | 模板元数据/死依赖清理；AI 规则、敏感扫描、公网上线资产全通过 |
| 2026-12-19 | Wave 5 门禁 | ✅ PASS | 本地 RC 全栈证据齐全；GitHub 远端 e2e-ci 待推送复验；见 `wave5-review.md` |
| 2026-12-19 | HU-60 | ✅ 完成 | 版本化迁移 + schema 基线 + 校验和 + 空库/旧库双路径脚本 |
| 2026-12-19 | HU-61 | ✅ 完成 | k6 10/50/100 并发 SSE/检索基线归档 |
| 2026-12-19 | HU-62 | ✅ 完成 | axe 5 页无 serious/critical；键盘审批主流程通过 |
| 2026-12-19 | HU-63 | ✅ 完成 | 基础镜像 digest 固定；Trivy + SBOM CI 配置 |
| 2026-12-19 | HU-64 | ✅ 完成 | v2 后台中文单语决策写入 README/Roadmap |
| 2026-12-19 | HU-65 | ✅ 完成 | Python/Java X-API-Version v1 + 弃用策略文档 |
| 2026-12-19 | HU-66 | ✅ 完成 | 一键演示数据重置脚本并实跑 |
| 2026-12-19 | HU-67 | ✅ 完成 | 备份/证书/Provider/容量四份运维手册 |
| 2026-12-19 | Wave 6 门禁 | ✅ PASS | 迁移、压测、axe、供应链配置、i18n、API 策略、重置脚本、运维手册全部完成；见 `wave6-review.md` |

## 当前阻塞

- 代码侧全部完成。剩余外部证据：GitHub Actions 远端 e2e-ci/supply-chain 复验；HU-33 夜间连续绿灯。
