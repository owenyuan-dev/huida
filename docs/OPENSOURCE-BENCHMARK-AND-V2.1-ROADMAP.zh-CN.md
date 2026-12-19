# Huida（慧答）开源对标矩阵与 v2.1 标杆演进路线图

> English: [OPENSOURCE-BENCHMARK-AND-V2.1-ROADMAP.md](./OPENSOURCE-BENCHMARK-AND-V2.1-ROADMAP.md)  
> **定位**：单企业内网私有化 AI 知识库与业务副驾驶标杆平台（Java 业务安全治理 + Python 纯 AI 引擎解耦）。  
> **最后校准**：2026-12-19（基于仓库 HEAD `801ad51` 源码级深度审计）  
> **战略目标**：清零源码级 P0/P1 隐患，补齐“真 LLM 流式 + 真 30 题 Live 评测 + 离线解析 + 标准 OIDC 认证”最后几块拼图，打造经得起生产与技术专家挑刺的开源标杆与作品集旗舰。

---

## 一、与主流开源知识库/AI 平台的差异化定位

| 维度 | `Onyx`（原 Danswer） | `RAGFlow` | `MaxKB` | **`Huida v2`（本项目的差异化护城河）** |
| :--- | :--- | :--- | :--- | :--- |
| **核心强项** | 企业多源连接器生态、权限同步 | DeepDoc 复杂版面解析与可视化切片 | 轻量开箱即用、低门槛问答应用编排 | **Java 业务交易治理 + Python 纯 AI 引擎物理隔离**：把“查知识”真正推进到“带悲观锁与 HITL 审批的业务闭环” |
| **权限与隔离深度** | 文档源 ACL 同步 | 知识库级团队权限 | 应用/知识库权限 | **单库双维度硬隔离**：文档检索 SQL 前置 `security_level <= N` + Text2SQL `sqlglot` AST 强制 `Paren` 部门重写 + `readonly_analyst` 只读库角色 |
| **写事务安全** | 非交易型系统 | 非交易型系统 | 弱业务事务编排 | **Java 唯一写源**：`SELECT ... FOR UPDATE` 固定加锁顺序防死锁、事务提交后再异步回调恢复 LangGraph + `retry-resume` 补偿 |
| **部署资源开销** | 较重（Vespa + PG + Redis + 多 Worker） | 较重（ES/Infinity + MinIO + MySQL + Redis） | 中等 | **三档按需裁剪**：完整版（4–6GB）/ Lite（2.5–3GB）/ RAG-Only（1.5–2GB），ParadeDB 单库兼顾向量与中文 BM25 |
| **嵌入与多端生态** | Web 应用为主 | Web / API | iframe / JS 嵌入 | **Shadow DOM 样式零污染 UMD 挂件** + 零依赖 `@huida/sdk` + `uni-app` 6 端（含鸿蒙）+ `@huida/cli` 密级灌库 |

---

## 二、建议引入/对标的新一代开源组件矩阵

> 原则：保持主仓 **MIT License** 洁净，AGPL 外部工具仅作为独立 HTTP Sidecar 调用，绝不拷入源码。

| 演进领域 | 推荐开源项目 | 协议 | 精准借鉴 / 集成点（✅ 要做的） | 明确克制点（❌ 不做的） |
| :--- | :--- | :---: | :--- | :--- |
| **纯离线 PDF 解析** | **`docling-project/docling`**（首选） / `opendatalab/MinerU`（备选容器） | MIT / AGPL | 补齐 Air-Gapped 离线部署的最后一公里：在无云端 `qwen-vl-ocr` 时，提供可切换的开源结构化表格/公式/页码解析 Provider | 不在主进程硬绑定重 GPU 依赖；`MinerU` 若接入仅通过独立 Sidecar HTTP 契约隔离 |
| **企业身份认证（替代硬编码）** | **Spring Security OAuth2 + 标准 OIDC（可对接 `Authentik` / `Keycloak` / 企微 / 钉钉）** | Apache-2.0 / MIT | 替换 `RbacUserStore` 内存明文账号；支持将 OIDC ID Token Claim 映射为 `role`、`allowed_departments` 与 `max_security_level` | 不在 `huida` 内部自造复杂组织架构/RBAC 管理后台，坚持标准协议对接企业既有 IdP |
| **LLM 红队与 Live 回归** | **`promptfoo/promptfoo`** | MIT | 以声明式配置补充安全红队用例（Prompt 注入、跨密级套话、SQL 变体攻击）并与 `eval/run_agent_eval.py --mode live` 联动 | 仅作为离线/夜间 CI 测试工具，不进入运行时镜像 |
| **跨服务可观测** | **OpenTelemetry + Spring Boot Actuator + Prometheus** | Apache-2.0 | 补齐 Java WebFlux ↔ Python FastAPI 的标准分布式 Trace（替换仅靠 `X-Request-ID` 日志人工串联）与 `/metrics` 延迟/Token/拒答指标 | 不强制捆绑整套 Grafana/Tempo 进基础 Compose，保持可选 `--profile observability` |
| **增量同步与切片微调** | **`onyx-dot-app/onyx`** & **`infiniflow/ragflow`** | MIT / Apache-2.0 | 借鉴 `Onyx` 增量哈希同步机制与 `RAGFlow` 切片可视化干预（支持人工微调高频错答文档的父子块与权重） | 不引入重型搜索引擎集群，坚持 ParadeDB 单库架构 |
| **多渠道人工坐席交接** | **`chatwoot/chatwoot`** | MIT | 对接 `channels/` 与官网挂件的低置信度转人工状态机，或直接作为可选外部人工收件箱通过 Webhook 协作 | 不在 `huida` 重写重型多坐席客服工作台 |

---

## 三、源码级审计发现与 v2.1 施工切片（按优先级）

基于 2026-12-19 全仓逐文件审计，以下问题在“技术标杆与企业生产交付”维度最具决定性，拆分为 3 个独立可验收切片：

### 切片 V2.1-A：P0 真实缺陷与安全红线清零（最高优先级，预计 1–1.5 天）

| 编号 | 源码定位 | 实证问题与风险 | 修复方案 | 验收标准 |
| :---: | :--- | :--- | :--- | :--- |
| **A1** | [PythonAiClient.java](../gateway-java/src/main/java/com/huida/gateway/integration/PythonAiClient.java)（L42–62） | `fetchAllKbs()` 调 `/api/v1/kbs` 时**漏传 `X-Admin-Key`**（`RagProxyController` 已传）；生产开启 `ADMIN_API_KEY` 后返回 401 并被 `.onErrorResume()` 静默吞为 `[]`，导致 Agent 路径 RAG 检索全部失效 | 为 `PythonAiClient.fetchAllKbs()` 注入 `X-Admin-Key`（或为 `/api/v1/kbs` 增加受控内部读鉴权 `X-Internal-Token`），并在 401/403 时显式告警而非静默降级 | 新增 Java + Python 联调单测与 CI 冒烟：开启 `ADMIN_API_KEY` 后 Agent 路由可正常获取授权 KB 交集并命中 RAG 引用 |
| **A2** | [mcp_server/server.py](../mcp_server/server.py)（L35–53） | `FastMCP` 硬编码 `host="127.0.0.1"` 导致 Docker 容器间访问 `http://mcp:8020/mcp` 必然不通；且 standalone HTTP 入口无中间件解析鉴权头并写入 `ContextVar`，所有外部请求均落入默认 `public` 上下文 | 改为 `os.getenv("MCP_HOST", "0.0.0.0")`（在 Compose 仅暴露内部网络不映射宿主机公网）；补齐 ASGI 中间件校验 `X-Internal-Token` 并从受控身份头注入 `McpCallerContext` | Docker 内跨容器调用 MCP 成功；无有效内部签名头返回 401；传入合法部门头后 `get_order_detail` 按对应部门隔离返回 |
| **A3** | [RbacUserStore.java](../gateway-java/src/main/java/com/huida/gateway/security/RbacUserStore.java)（L23–31） & [GatewayProperties.java](../gateway-java/src/main/java/com/huida/gateway/config/GatewayProperties.java) | 7 个明文 `"123456"` 演示账号硬编码于内存且生产启动无禁启硬门禁 | 增加 `GATEWAY_ALLOW_DEMO_ACCOUNTS` 开关（`APP_ENV=production` 时默认 `false` 且启动强校验）；补齐基于数据库表或 OIDC 配置的真实认证 Provider 接口与文档 | `APP_ENV=production` 下默认拒绝演示账号登录；新增单测覆盖生产启动守卫 |
| **A4** | [web/nginx.conf](../web/nginx.conf) & [infra/Caddyfile](../infra/Caddyfile) | 反代直接透传 `/gateway-api/` 与 `/rag-api/`，未在边缘层显式阻断 `/internal/*` 路径 | 在 Nginx 与 Caddy 规则中对 `^/(gateway-api|rag-api)/internal/` 直接返回 `403` | `curl` 经 Nginx/Caddy 访问任意 `/internal/*` 端点返回 `403` |

---

### 切片 V2.1-B：真 LLM 综合、真 Token 流式与 30 题 Live 评测背书（标杆核心，预计 2–3 天）

**现状落差**：
- `src/huida/api/lifespan.py:56-64` 装配 `AgentDependencies` 时未传入 `synthesize_fn`，生产实际回退到 `_default_synthesize_answer()` 模板拼接，且 `src/huida/agent/service.py:317-323` 按 48 字符切分模拟流式。
- `src/huida/agent/router.py:79-129` 仅含正则/关键词规则，缺少自然语言变体的低置信度 LLM 兜底与多轮对话记忆。
- `eval/results/` 仅有 `--mode mock` 报告，尚无真实双后端 + 真实 LLM 的 `agent_eval_live_report.md` 实测基线。
- HITL 审批流在「普通员工发起 → 主管在 `/agent/approvals` 审批」跨角色场景下，发起人端缺少终态回推或线程状态查询接口。

**施工清单**：
1. **接通真 LLM 综合与真流式**：在 `lifespan.py` 注入基于 `LLMProvider` 的异步流式 `synthesize_fn`，改造 `agent/service.py` 直接消费 LLM async token stream，同时保留 `request.is_disconnected()` 逐 token 止损与离线降级模板兜底。
2. **补齐意图路由 LLM 兜底与多轮摘要**：保留确定性规则快路径（低延迟、高安全防误触），仅对规则未命中的模糊查询触发轻量结构化 LLM 分类；在 `AgentState` 引入有界最近 $N$ 轮对话历史摘要以支持多轮指代。
3. **跑通并固化 30 题 Live 评测基线**：在真实 ParadeDB + Java `:8090` + Python `:8000` + 真实 LLM 环境下执行 `uv run python eval/run_agent_eval.py --mode live`，生成并落盘 `eval/results/agent_eval_live_report.md`（附真实意图准确率、SQL 拦截率、零越权泄漏与 P50/P95 延迟）。
4. **打通 HITL 发起人端闭环**：Java 网关新增受权接口 `GET /api/gateway/agent/threads/{threadId}`（校验发起人或管理员权限）透传 Python Checkpointer 状态，前端 `web/src/views/rag/agent/index.vue` 在挂起态自动温和轮询或展示「刷新审批结果」实时回显终态答复。

**验收标准**：
- Agent 对话首字延迟显著改善且为真实模型 Token 流式输出；
- `eval/results/agent_eval_live_report.md` 正式入仓且核心安全指标（SQL 拦截率 100%、跨部门/越密级泄漏 0）达标；
- 跨角色 HITL 场景下，员工端可在主管批准/驳回后看到最终恢复答复。

---

### 切片 V2.1-C：生产可靠性、契约闭环与开源门面打磨（预计 2 天）

**施工清单**：
1. **消除异步事件循环违规**：将 `src/huida/api/public_guard.py` 从同步 `redis.Redis` 迁移至 `redis.asyncio`，严格践行 `async def` 路由零同步阻塞 IO 红线。
2. **文档解析防重启卡死**：为 `documents` 表 `processing` 状态增加启动自愈扫描（重启后将超时未完成的 `processing` 标记为 `failed_interrupted` 并支持一键重试，或接入轻量 PG 任务轮询 Worker）。
3. **前后端契约与依赖卫生**：
   - 让 `web/src/api/rag.ts` 与 `agent.ts` 实际消费 `web/src/api/openapi.d.ts` 生成类型，消除手工 interface 漂移；
   - 清理 `web/package.json` 残留原模板元数据（`repository`/`homepage`/`bugs`）及未用依赖（如 `@vueup/vue-quill`）；
   - 清理 `pyproject.toml` 未导入依赖（`langchain-mcp-adapters`/`langchain-openai`）与 `mcp_server/pyproject.toml` 残留的 `psycopg`；
   - 将 `/api/v1/widget/config` 中的 `suggested_questions` 改为环境变量/知识库配置驱动，移除硬编码演示语料文案。
4. **最小可观测与离线解析预研**：
   - 为 Java 接入 Spring Boot Actuator + Prometheus `/actuator/prometheus`，为 Python 暴露 `/metrics`（检索耗时、LLM Token、拒答率、限流计数）；
   - 在 `src/huida/providers/ocr.py` 抽象离线解析扩展点，验证 `Docling`（MIT）作为无外网 OCR 备选的可行性方案。

**验收标准**：
- `uv run ruff check`、`uv run pytest --cov=huida`、`mvn -f gateway-java/pom.xml test`、`pnpm --dir web type-check && build` 与 GitHub Actions `e2e-ci` 全绿；
- 公开仓库无模板元信息残留、无未声明死依赖。

---

## 四、作品集与开源背书呈现清单（v2.1 收官后同步更新 README 与文档站）

当 V2.1-A/B/C 完成后，`huida` 的对外技术叙事可压缩为 **5 条可复现、有实证的硬核卖点**：
1. **双后端零信任物理隔离**：Java WebFlux 独占业务写事务与悲观锁 + Python 纯 AI 引擎，补齐边缘 `/internal/*` 阻断与生产认证门禁。
2. **数据库级安全纵深防御**：ParadeDB 单库前置密级 ACL + `sqlglot` AST 六重防线 + `readonly_analyst` 只读库角色 + 真库 `EXPLAIN (ANALYZE, BUFFERS)` 实测（`0.110 ms` 单行锁）。
3. **双量化真实评测证据链**：40 题异源 RAG 消融报告（`Recall@5` `59.4% → 100%`，`MRR@5` `0.545 → 0.938`）+ **真双后端 30 题 Live Agent 评测报告**（不再仅有 Mock 分数）。
4. **全栈自动化 CI 质量门禁**：Java 并发锁单测 + Python 覆盖率门禁 + 全栈 Docker Compose Playwright E2E（覆盖 Auth、Admin BFF、Approval 批准/驳回、Knowledge、Leads、Eval）。
5. **从 2C2G 到企业内网的工程弹性**：`rag-only`（1.5–2GB）/ `lite`（2.5–3GB）/ 完整版（4–6GB）三档一键编排 + Shadow DOM 一行嵌入生态，且支持作为外部系统的轻量知识库 Sidecar 复用。
