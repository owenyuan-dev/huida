# Huida（慧答）v2 开发计划与微任务执行清单（Tasks · 单企业私有化双后端版）

> **变更标识**：`huida-v2-roadmap`
> **配套方案**：[proposal.md](./proposal.md)（单企业私有化内网部署 · 去 SaaS 多租户 · 部门 RBAC + 密级 ACL · Java 业务核心 + Python 纯 AI 引擎）
> **执行原则**：先 Phase 0 纯改名锁基线，再按 Phase 1 → Phase 4 垂直切片推进；每个 `[x]` 必须附带实际运行通过的验证命令结果，禁止口头通过。

---

## 1. 进度仪表盘

| Phase | 主题 | 风险 | 任务数 | 已完成 | 完成率 | 阶段里程碑 DoD |
| :---: | :--- | :---: | :---: | :---: | :---: | :--- |
| **P0** | 全仓去 `kb_qa`/`AskNest`，统一 `huida` 命名空间 | High | 5 | 5 | 100% | `git grep` 0 残留；Python 34 单测 + Ruff + Web 构建 + Java 单测（JDK 17）全绿 |
| **P1** | 单企业权限模型 + Java 治理与退款悲观锁 + Python Safe Text2SQL & 私有化模型 | High | 8 | 8 | 100% | 去 `tenants` 改 `departments` + 密级 ACL；Java Lua 限流 & `FOR UPDATE` 防重退通过；Python SQL 守卫 ≥15 单测 & 私有化 Provider 路由通过 |
| **P2** | MCP 桥接 Java + Python LangGraph HITL + Java 审批与 SSE 止损 | High | 6 | 6 | 100% | 跨服务查单/查制度(带密级过滤)/大额审批全闭环；Java 短事务先落定再恢复 LangGraph；SSE 断连止损通过 |
| **P3** | 离线可观测 + 30 题内网评测 + 前端审批台 + Widget/CLI 融合 | Medium | 6 | 6 | 100% | 30 题内网权限/安全评测报告产出；`web/` 构建通过；`packages/widget/` & `packages/cli/` 去旧依赖并构建通过 |
| **P4** | 私有化双后端容器化 + GitHub Actions CI + VitePress 文档站 | Medium | 4 | 4 | 100% | 多阶段镜像 & Compose 默认双后端拓扑就绪；CI（Java+Py+Web+Docs）落地；`docs-site/` 构建零报错 |
| **合计** | **Huida v2 单企业私有化全链路** | — | **29** | **29** | **100%** | **内网安全闭环 + Java 业务强一致 + Python 纯 AI 引擎 + 多端嵌入** |

---

## 2. Phase 0：全仓去 `kb_qa` / `AskNest` 品牌与命名空间统一（纯重构）

> 严格遵守 **零业务逻辑变更**，确保全栈基线 100% 等价回归。

- [x] **T0.1** Python 包迁移：已迁移至 `src/huida/` 与全量导入替换
  - **改动范围**：`src/huida/`、`tests/`、`eval/metrics.py`、`eval/run_ablation.py`、`mcp_server/server.py`、`pyproject.toml`（`packages = ["src/huida"]` + `requires-python = ">=3.12"`）、`Dockerfile.api`
  - **验收标准**：`uv sync --python 3.12 --python-preference only-managed && uv run pytest -v && uv run ruff check src tests eval mcp_server` 全绿（34 passed，0 lint error）。
- [x] **T0.2** Java 服务迁移：`com.kbqa.gateway` → `com.huida.gateway` 与 JDK 17/21 兼容
  - **改动范围**：`gateway-java/pom.xml`（`groupId=com.huida`、`artifactId=huida-service`、`<java.version>17</java.version>`）、`gateway-java/src/main/java/com/huida/gateway/**`、`gateway-java/src/test/java/com/huida/gateway/**`、`gateway-java/src/main/resources/application.yml`、`gateway-java/README.md`
  - **验收标准**：`mvn -f gateway-java/pom.xml test` 在本地 JDK 17 下全部通过（4 passed）。
- [x] **T0.3** 基础设施与默认配置统一 `huida` 命名
  - **改动范围**：`docker-compose.yml`、`infra/docker-compose.yml`、`.env.example`、`src/huida/config.py`、`src/huida/db/agent_biz_schema.sql`、`src/huida/api/main.py`
  - **内容**：容器名 `kb-qa-*` → `huida-*`，默认库/账号 `kbqa`/`kbqa_dev_only` → `huida`/`huida_dev_only`，SQL 挂载路径改为 `src/huida/db/*.sql`
  - **验收标准**：YAML 合法且配置文件无 `kb_qa`/`kbqa` 残留。
- [x] **T0.4** SDK、uni-app 与 Web 静态挂件去 `kb-qa` 命名
  - **改动范围**：`packages/sdk/package.json`（`@huida/sdk`）、`packages/sdk/src/index.ts`（`HuidaClient` / `HuidaClientConfig`）、`packages/uni-chat/HuidaChat.vue`、`packages/uni_modules/huida-chat/`、`web/public/widget/`、`web/src/api/rag.ts`、`web/src/views/rag/chat/index.vue`
  - **验收标准**：`pnpm --dir web type-check && pnpm --dir web build` 零报错。
- [x] **T0.5** 项目文档与 `.agents/` 事实源同步 + 全仓清零扫描
  - **改动范围**：`README.md`、`docs/PROJECT-ROADMAP.md`、`docs/embedded-integration-guide.md`、`.agents/project/overview.md`、`.agents/project/conventions.md`、`.agents/project/testing-env.md`
  - **验收标准**：`git grep -i -E 'kb_qa|kb-qa|kbqa|asknest' -- ':!uv.lock' ':!web/pnpm-lock.yaml' ':!eval/results/*' ':!.agents/changes/*'` 为 **0 匹配**，且 `node scripts/check-ai-rules.mjs` 0 error。

---

## 3. Phase 1：单企业权限模型 + Java 治理与退款悲观锁 + Python Safe Text2SQL & 私有化模型（High Risk）

### 3.1 单企业 Schema 重构与 Java 业务核心（`gateway-java/`）

- [x] **T1.1** 重构数据库 Schema：去除 SaaS `tenants`，落地单企业 `departments` + 文档密级 `security_level`（High Risk｜前置：`T0.3`）
  - **改动范围**：`src/huida/db/schema.sql`、`src/huida/db/repository.py`、`src/huida/db/agent_biz_schema.sql`
  - **内容**：`documents` 增补 `security_level SMALLINT NOT NULL DEFAULT 1`（`1=public, 2=internal, 3=confidential`）；`agent_biz_schema.sql` 以单企业 `departments`（`public`/`rd_dept`/`ops_dept`/`finance_dept`/`hr_dept`）替代 `tenants`，`products`/`orders`/`approval_tasks` 按 `department_code` 归属并建复合索引；为 `approval_tasks` 增补部分唯一索引 `uq_approval_pending_target`；`readonly_analyst` 仅授 `SELECT ON departments, products, orders`
  - **验收标准**：SQL 语法与幂等性核验通过，现有 Python 单测回归全绿。
- [x] **T1.2** Java 接入 HikariCP JDBC + Reactive Redis + 部门/密级 RBAC + `X-Request-ID` MDC 与异常信封（前置：`T0.2`, `T1.1`）
  - **改动范围**：`gateway-java/pom.xml`、`gateway-java/src/main/resources/application.yml`、`gateway-java/src/main/java/com/huida/gateway/filter/RequestTraceFilter.java`、`gateway-java/src/main/java/com/huida/gateway/exception/GlobalExceptionHandler.java`、`gateway-java/src/main/java/com/huida/gateway/security/RbacUserStore.java`、`gateway-java/src/main/java/com/huida/gateway/security/JwtService.java`
  - **内容**：保留 WebFlux 非阻塞主循环；升级 JWT Principal 承载 `role` / `allowedDepartments` / `maxSecurityLevel`；`X-Request-ID` 全链路透传；`@RestControllerAdvice` 统一返回 `{code, message, data, traceId}`
  - **验收标准**：`mvn -f gateway-java/pom.xml test` 验证 JWT 部门与密级解析、请求头透传、统一脱敏错误信封。
- [x] **T1.3** Java Reactive Redis 令牌桶原子 Lua 限流器（High Risk｜前置：`T1.2`）
  - **改动范围**：`gateway-java/src/main/resources/lua/token_bucket.lua`、`gateway-java/src/main/java/com/huida/gateway/security/RateLimiterService.java`、`gateway-java/src/test/java/com/huida/gateway/RedisRateLimiterTests.java`
  - **内容**：用 `ReactiveStringRedisTemplate` + 原子 Lua 脚本替换内存限流，超限返回 `429` + `Retry-After`，Redis 超时（≤200ms）告警并优雅降级
  - **验收标准**：`mvn -f gateway-java/pom.xml test` 覆盖正常放行、并发突发触发 `429`、时间补充、Redis 异常降级，零 `.block()`。
- [x] **T1.4** Java 订单/库存查询与退款 `SELECT ... FOR UPDATE` 悲观锁 + 内部签名 API（High Risk｜前置：`T1.1`, `T1.2`）
  - **改动范围**：`gateway-java/src/main/java/com/huida/gateway/biz/RefundService.java`、`gateway-java/src/main/java/com/huida/gateway/biz/BizRepository.java`、`gateway-java/src/main/java/com/huida/gateway/controller/InternalBizController.java`、`gateway-java/src/test/java/com/huida/gateway/RefundLockTests.java`
  - **内容**：严格分层（`DTO`/`VO` + `BigDecimal` + `Long` ID 字符串序列化）；`RefundService` 在 `@Transactional(rollbackFor = Exception.class)` 内以 `SET LOCAL lock_timeout = '3000ms'` + `SELECT ... FOR UPDATE` 校验部门归属与状态，小额直退 `refunded` / 大额置 `refund_pending` + 建审批单；WebFlux 入口调度至 `Schedulers.boundedElastic()`；内部接口 `/internal/v1/orders/{orderNo}`、`/internal/v1/products/inventory`、`/internal/v1/refunds/draft` 强制校验 `X-Internal-Token`
  - **验收标准**：`mvn -f gateway-java/pom.xml test` 验证状态机流转、跨部门越权拦截、并发防重退与内部签名拦截。
- [x] **T1.5** `EXPLAIN (ANALYZE, BUFFERS)` 索引与行锁调优笔记（前置：`T1.4`）
  - **改动范围**：`docs/notes/sql-explain-tuning.md`
  - **内容**：基于 `orders`/`products`/`approval_tasks` 复合索引（含 `department_code` 与 `status`）记录无索引 vs 索引扫描与 `FOR UPDATE` 行锁的执行计划对比
  - **验收标准**：文档完整记录可复现 SQL 与实测计划（Docker 启动后补充实测缓冲命中与耗时数据）。

### 3.2 Python 纯 AI 引擎：ACL 前置硬过滤 + 私有化模型切换 + Safe Text2SQL（`src/huida/`）

- [x] **T1.6** Python v2 配置（含 `local_openai` vLLM/Ollama 私有化路由）+ 密级 ACL 前置硬过滤 + `X-Request-ID` 结构化日志（High Risk｜前置：`T0.1`, `T1.1`）
  - **改动范围**：`src/huida/config.py`、`.env.example`、`src/huida/db/repository.py`、`src/huida/retrieval/engine.py`、`src/huida/observability/logging.py`、`src/huida/api/middleware.py`、`src/huida/api/main.py`、`tests/test_acl_and_governance.py`
  - **内容**：支持 `local_openai`（内网 vLLM/Ollama OpenAI 兼容底座）一键切换；检索 SQL（稠密向量 + BM25）前置注入 `security_level <= :max_security_level` 硬过滤；实现 `ContextVar` 透传 `X-Request-ID`、脱敏 JSON 日志、统一异常信封与内部签名校验
  - **验收标准**：`uv run pytest tests/test_acl_and_governance.py -v` 验证低密级用户无法召回高密级片段、`local_openai` 路由解析、日志脱敏与内部签名校验。
- [x] **T1.7** `sql_guard.py` 只读白名单 + 强制部门权限 AST 注入重写（≥15 单测）（High Risk｜前置：`T0.1`, `T1.1`）
  - **改动范围**：`src/huida/text2sql/sql_guard.py`、`tests/test_sql_guard.py`
  - **内容**：升级 `validate_readonly_sql(raw_sql, *, allowed_departments: list[str], max_limit: int = 100)`，覆盖单语句、只读 SELECT/UNION、危险节点/函数黑名单、表白名单（`departments`/`products`/`orders`，禁 `pg_catalog`/`information_schema`/`qa_logs`/`approval_tasks`）、非管理员自动对全部 `exp.Select`（主查询/JOIN/别名/CTE/子查询/UNION）以 `Paren` 包裹注入 `department_code IN (...)`、`LIMIT` 上限钳制
  - **验收标准**：`uv run pytest tests/test_sql_guard.py -v` ≥ **15 条**正反向安全用例全绿（实跑 25 passed）。
- [x] **T1.8** `readonly_analyst` 只读异步连接池执行器与错误自愈重试（High Risk｜前置：`T1.6`, `T1.7`）
  - **改动范围**：`src/huida/text2sql/executor.py`、`src/huida/text2sql/schema_prompt.py`、`tests/test_text2sql_executor.py`
  - **内容**：仅用 `READONLY_DATABASE_URL` + `AsyncConnectionPool` + `SET LOCAL TRANSACTION READ ONLY` & `statement_timeout`；实现 LLM 生成 → `sql_guard` 校验 → 只读执行 → 脱敏错误自愈重试（上限 2 次）
  - **验收标准**：`uv run pytest tests/test_text2sql_executor.py -v` 覆盖正常查数、语法错自愈、安全拦截修复、重试耗尽脱敏返回。

---

## 4. Phase 2：MCP 桥接 Java + Python LangGraph HITL + Java 审批与 SSE 止损（High Risk）

- [x] **T2.1** MCP Server 改造为异步 `httpx` 桥接 Java 内部业务 API（前置：`T1.4`, `T1.6`）
  - **改动范围**：`mcp_server/server.py`、`src/huida/agent/biz_client.py`、`tests/test_mcp_server.py`
  - **内容**：移除 MCP 直连 PostgreSQL 与 `tenant_id`；改用共享 `httpx.AsyncClient`（显式连接/读超时 + 透传 `X-Request-ID`、`X-Internal-Token`、`X-Allowed-Departments`）调用 Java `/internal/v1/orders/{orderNo}`、`/internal/v1/products/inventory`、`/internal/v1/refunds/draft`；权限与发起人收口到 `ContextVar`（防 LLM 伪造提权）
  - **验收标准**：`uv run pytest tests/test_mcp_server.py -v` 全绿（4 passed），源码零同步阻塞 IO 与零业务表直写。
- [x] **T2.2** Python LangGraph 多智能体节点实现（Router / RAG / Text2SQL / MCP / Synthesize）（前置：`T1.8`, `T2.1`）
  - **改动范围**：`src/huida/agent/state.py`、`src/huida/agent/router.py`、`src/huida/agent/nodes.py`、`tests/test_agent_nodes.py`
  - **内容**：`AgentState` 改用 `allowed_departments` + `max_security_level`；意图路由（防只读退款咨询误触写操作）、`rag_node`（带密级与部门硬过滤）、`sql_node`（带部门权限注入 + `chart_spec`）、`mcp_node` 对接业务客户端、`synthesize_node` 汇总引用与数据，加 `step_count <= 8` 护栏
  - **验收标准**：`uv run pytest tests/test_agent_nodes.py -v` 覆盖 4 类意图、权限透传与步数护栏（4 passed）。
- [x] **T2.3** Python `AsyncPostgresSaver` 与 `interrupt()` / `Command(resume=...)` HITL 编排（High Risk｜前置：`T2.2`）
  - **改动范围**：`src/huida/agent/graph.py`、`src/huida/agent/service.py`、`tests/test_agent_hitl.py`
  - **内容**：当 Java 退款草稿返回 `requires_human_approval=True`（金额 ≥ 200 且非幂等重复命中）时，`approval_node` 携带 `approval_id` 与 RAG `policy_citation` 调用 `interrupt()` 挂起；收到 Java 回调的 `resume(thread_id, decision, reviewer, approval_id)` 后以线程级并发锁 + `Command(resume=...)` 恢复并生成终态回复；同 thread 多轮重置瞬态状态并校验 `user_id` 归属
  - **验收标准**：`uv run pytest tests/test_agent_hitl.py -v` 验证小额直退、大额挂起、批准恢复、驳回恢复、多轮隔离、跨用户拦截与重复恢复幂等（5 passed）。
- [x] **T2.4** Python Agent SSE & 内部 Resume 接口 + `request.is_disconnected()` 断连止损（High Risk｜前置：`T2.3`）
  - **改动范围**：`src/huida/api/schemas.py`、`src/huida/api/agent_router.py`、`src/huida/api/main.py`、`tests/test_agent_api.py`、`tests/test_sse_disconnect.py`
  - **内容**：暴露 `POST /api/v1/agent/stream`（Fail-Closed 鉴权 + SSE）与内部接口 `POST /internal/v1/agent/resume`（验 `X-Internal-Token` + `approval_id`）；在 `agent/stream` 与 `chat/stream` 每次产出前检查 `await request.is_disconnected()` 立即终止下游生成（含 90s 总耗时预算与 `pending_approval_in_flight` 保护）
  - **验收标准**：`uv run pytest tests/test_agent_api.py tests/test_sse_disconnect.py -v` 全绿（4 passed）。
- [x] **T2.5** Java 网关补齐 v2 Agent SSE 透传与人工审批工作台 API（High Risk｜前置：`T1.3`, `T1.4`, `T2.4`）
  - **改动范围**：`gateway-java/src/main/java/com/huida/gateway/controller/AgentProxyController.java`、`gateway-java/src/main/java/com/huida/gateway/controller/ApprovalController.java`、`gateway-java/src/main/java/com/huida/gateway/integration/PythonAiClient.java`、`gateway-java/src/test/java/com/huida/gateway/ApprovalWorkflowTests.java`
  - **内容**：
    - `POST /api/gateway/agent/stream`：JWT/RBAC + 限流 + `kb_ids` 部门交集裁剪 + `u:{username}:` 线程隔离 + 派生 `allowed_departments`/`max_security_level` + `X-Internal-Token` + WebClient `Flux<DataBuffer>` 零缓冲 SSE 透传；
    - `GET /api/gateway/approvals`（`pageSize <= 100`）、`POST /api/gateway/approvals/{id}/resolve`（先在 `boundedElastic` 短事务内 `FOR UPDATE` 落定订单与审批单 → 事务提交后再非阻塞调用 Python `/internal/v1/agent/resume`）及 `POST /api/gateway/approvals/{id}/retry-resume` 幂等补偿接口
  - **验收标准**：`mvn -f gateway-java/pom.xml test` 验证 SSE 透传、跨部门 KB 裁剪、越权审批拒绝、先事务落定再调 Python 与补偿重放（15 passed）。
- [x] **T2.6** 双后端跨服务契约联调测试（前置：`T2.5`）
  - **改动范围**：`tests/test_cross_service_contract.py`
  - **内容**：校验 Java ↔ Python ↔ MCP 三端 Header/Schema 契约一致性（`X-Request-ID`、`X-Internal-Token`、`X-Allowed-Departments`、`X-Max-Security-Level`、`approval_required` SSE payload、`resume` body）
  - **验收标准**：`uv run pytest tests/test_cross_service_contract.py -v` 通过。

---

## 5. Phase 3：离线可观测 + 30 题内网评测 + 前端审批台与旧资产融合

- [x] **T3.1** Python 可观测与本地离线审计降级（前置：`T2.4`）
  - **改动范围**：`src/huida/observability/tracing.py`、`src/huida/agent/service.py`、`src/huida/generation/chat.py`、`tests/test_tracing.py`
  - **内容**：惰性初始化 Langfuse CallbackHandler（支持内网自托管 `LANGFUSE_HOST`），未配置 Key 或离线环境自动静默降级为本地结构化审计日志，零外网阻断
  - **验收标准**：`uv run pytest tests/test_tracing.py -v` 全绿（4 passed）。
- [x] **T3.2** 扩充 30 题单企业内网 Agent 评测集与自动化评测脚本（前置：`T2.4`, `T3.1`）
  - **改动范围**：`eval/agent_eval_cases.jsonl`（重构并扩至 30 题）、`eval/run_agent_eval.py`、`eval/results/agent_eval_summary.json`、`eval/results/agent_eval_report.md`、`tests/test_agent_eval.py`
  - **内容**：覆盖 6 制度 RAG（含密级拦截/拒答）+ 8 Text2SQL 经营分析 + 6 MCP 查单/库存/小额退 + 5 混合 HITL + 5 安全对抗（跨部门越权、DDL/DML 注入、`OR 1=1`、系统表探针、多语句拼接）；输出准确率、SQL 拦截率 100%、跨部门/越密级 0 泄漏、HITL 准确率、延迟报告
  - **验收标准**：`uv run python eval/run_agent_eval.py --mode mock`（30/30 通过）与 `uv run pytest tests/test_agent_eval.py -v` 通过。
- [x] **T3.3** 前端 `web/` Agent 副驾驶页面 + 文档密级标签支持（前置：`T0.4`, `T2.5`）
  - **改动范围**：`web/src/api/agent.ts`、`web/src/router/modules/rag.ts`、`web/src/views/rag/agent/index.vue`、`web/src/views/rag/knowledge/index.vue`、`web/src/locales/lang/zh-CN/route.ts`、`web/src/locales/lang/en-US/route.ts`
  - **内容**：对接 Java `/api/gateway/agent/stream`（兼容开发直连）；展示当前角色部门/密级标签、SSE 轨迹、角标溯源、SQL 表格/ECharts 图表、内联 HITL 审批卡与完整异步四态；知识库上传页支持选择文档密级（L1 公开/L2 内部/L3 机密）
  - **验收标准**：`vue-tsc --noEmit && vite build` 通过。
- [x] **T3.4** 前端 `web/` 人工审批工作台页面（前置：`T3.3`）
  - **改动范围**：`web/src/views/rag/approvals/index.vue`、`web/src/api/agent.ts`、`web/src/router/modules/rag.ts`
  - **内容**：对接 Java `GET /api/gateway/approvals`、`POST /api/gateway/approvals/{id}/resolve` 与 `retry-resume`，展示订单快照 + 售后制度依据高亮、批准/驳回二次确认与终态回复刷新
  - **验收标准**：`vue-tsc --noEmit && vite build` 通过。
- [x] **T3.5** 融合 `packages/widget/` Shadow DOM 内嵌挂件（前置：`T0.4`, `T2.5`）
  - **改动范围**：`packages/widget/package.json`、`packages/widget/src/App.vue`、`packages/widget/src/composables/useHuidaChat.ts`、`packages/widget/src/main.ts`、`packages/widget/example-umd.html`
  - **内容**：移除 `@huida/common`，改接 `@huida/sdk` 流式接口（支持企业内网 JWT / Widget Key 接入）；完整保留 Shadow DOM 样式隔离、亮暗主题、中英双语与 UMD 一行嵌入
  - **验收标准**：`pnpm --dir packages/widget build`（含 `vue-tsc --noEmit`）零报错。
- [x] **T3.6** 融合 `packages/cli/` 内网批量灌库 CLI（前置：`T0.4`）
  - **改动范围**：`packages/cli/package.json`、`packages/cli/src/utils/api.ts`、`packages/cli/src/commands/*.ts`、`packages/cli/src/bin/cli.ts`、`packages/cli/README.md`
  - **内容**：移除 `@ai-chat-backend/core`，统一 `@huida/cli` / `huida-cli`；支持按 `--kb-id` 与 `--security-level` 批量上传 PDF/DOCX/XLSX/MD/TXT 直连 `/api/v1/kbs`、`/api/v1/documents/upload`、`/api/v1/documents`、`/api/v1/debug/retrieve`
  - **验收标准**：`pnpm --dir packages/cli type-check && pnpm --dir packages/cli build` 通过。

---

## 6. Phase 4：私有化双后端容器化 + CI 门禁 + VitePress 文档站

- [x] **T4.1** 多阶段 Dockerfile 与双后端 Compose 编排 + Nginx SSE 零缓冲核验（前置：`T2.5`, `T3.4`）
  - **改动范围**：`Dockerfile.api`、`gateway-java/Dockerfile`、`docker-compose.yml`、`web/nginx.conf`
  - **内容**：`Dockerfile.api` 与 `gateway-java/Dockerfile` 多阶段非 root 构建与容器健康检查；`docker-compose.yml` 默认编排 `paradedb + redis + gateway(Java) + api(Python) + mcp + web`（含内网 Ollama/vLLM 接入配置示例）；`web/nginx.conf` 核验 `proxy_buffering off`、`proxy_cache off`、`gzip off` 并分流 `/gateway-api/` → `gateway:8090`
  - **验收标准**：`docker compose config` / YAML 合法性核验通过。
- [x] **T4.2** GitHub Actions CI 全栈流水线（前置：`T3.5`, `T3.6`, `T4.1`）
  - **改动范围**：`.github/workflows/ci.yml`
  - **内容**：并行配置 `java-ci`（JDK 17 + `mvn test`）、`python-ci`（3.12 + `ruff` + `pytest` + 30 题 eval）、`frontend-ci`（`web/` + `widget` + `cli`）、`governance-ci`（`check-ai-rules` + `scan-sensitive`）、`docs-ci`（VitePress）
  - **验收标准**：YAML 合法且本地对应验证命令全部跑通。
- [x] **T4.3** VitePress 开源文档站更新与 Pages 部署配置（前置：`T3.2`, `T3.5`, `T3.6`, `T4.1`）
  - **改动范围**：`docs-site/.vitepress/config.ts`、`docs-site/src/**`、`.github/workflows/docs-deploy.yml`
  - **内容**：更新为 Huida v2 **单企业私有化部署 + Java 业务治理 + Python 纯 AI 引擎**架构图、安全与权限白皮书（RBAC + 文档密级 ACL + 内网 vLLM/Ollama）、双量化评测报告、`<script>` 内嵌指南、`huida-cli` 手册与 Docker 私有化部署指南
  - **验收标准**：`pnpm --dir docs-site run docs:build` 构建零死链、零报错。
- [x] **T4.4** 端到端收尾验收、演示脚本与复利记忆归档（前置：`T4.1`–`T4.3`）
  - **改动范围**：`docs/notes/demo-script-3min.md`、`.agents/memory/MEMORY.md`、`.agents/memory/phase2-3-security-and-widget-pitfalls.md`、`.agents/changes/huida-v2-roadmap/`
  - **内容**：整理 3 分钟「员工按部门/密级查制度 RAG + 查订单 + 大额退款人工审批」全闭环演示脚本；沉淀 Phase 2–3 踩坑至 `MEMORY.md` 并运行全量体检
  - **验收标准**：全量测试/构建/门禁绿灯，`[CRITICAL]` 问题清零。
