# Huida（慧答）v2 演进总览与全阶段技术方案（Proposal · 单企业私有化双后端版）

> **变更标识**：`huida-v2-roadmap`
> **状态**：`Phase 0 / Phase 1 / Phase 2 / Phase 3 已完成 · 准备推进 Phase 4`（已结合 Onyx / RAGFlow / MaxKB / AnythingLLM 行业私有化实践重构）
> **基线依据**：[PROJECT-ROADMAP.md](../../../docs/PROJECT-ROADMAP.md)、[tech-stack-architecture.md](../../../docs/tech-stack-architecture.md)、[overview.md](../../project/overview.md)
> **三大核心架构拍板**：
> 1. **单企业私有化内网部署（去 SaaS 多租户）**：面向“一企一部署、数据不出内网”的真实企业内部场景，**彻底移除 SaaS 多租户（`tenants` / `tenant_id`）设计**；改为企业级 **部门 RBAC（`department_code`）+ 文档密级 ACL（`security_level`：`public` / `internal` / `confidential`）前置硬过滤（Pre-filtering）+ 内网模型无缝切换（vLLM / Ollama OpenAI 兼容）+ 全链路合规审计**；
> 2. **全仓去 `kb_qa` 彻底改名**：前置执行 **Phase 0**，彻底清除全仓 `kb_qa` / `kb-qa` / `kbqa` / `AskNest` 历史命名，统一为 `huida`；
> 3. **Java / Python 双后端解耦（方案 B）**：
>    - **Java（`gateway-java/`，Spring Boot 3.4 + WebFlux + Java 17/21 兼容，`:8090`）** 承担**统一入口 BFF、JWT/RBAC、部门与密级权限派生、Reactive Redis 原子 Lua 限流、合规审计、以及核心业务写事务（部门/商品/订单/审批工单 CRUD + `SELECT ... FOR UPDATE` 退款悲观锁）**；
>    - **Python（`[迁移] src/huida/`，FastAPI + Python 3.12，`:8000`）** 纯粹承担 **AI 调用、检索算法与多智能体编排**（OCR/分块、Hybrid RAG + ACL 前置过滤、Safe Text2SQL 只读查数、LangGraph HITL、模型 Provider 抽象含 vLLM/Ollama 私有化、Langfuse/可观测与双离线评测），**业务表写权限物理收口在 Java**。
> **风险等级**：**High Risk**（涉及全仓包路径迁移、跨服务内部签名边界、文档密级与部门 ACL 前置过滤、Text2SQL 纵深防御、Java 事务退款悲观锁、WebFlux 非阻塞防 `.block()`、Redis 原子限流、LangGraph HITL 跨服务一致性与 SSE 断连止损）

---

## 1. 行业调研结论与架构定位

### 1.1 开源企业级私有化知识库架构对标（Onyx / RAGFlow / MaxKB / AnythingLLM）

调研主流自托管企业知识库后的四大共识：

1. **一企一实例，内网隔离取代 SaaS 多租户**：真实企业使用内部知识库关注“数据不出内网、闭源安全、可控部署”，物理隔离由独立部署保障；系统内真正的安全核心是 **部门隔离 + 密级分级（RBAC + Document-Level ACL）**，防止普通员工套出 HR 薪酬、财务报表或研发机密。
2. **检索期前置硬过滤（Pre-filtering）是唯一可靠防线**：绝不能靠 LLM Prompt 软约束权限（易被提示词注入绕过），也不宜只做召回后过滤（Post-filtering 会导致 Top-K 被无权片段占满而误拒答）；必须在 PostgreSQL / ParadeDB 的向量与 BM25 查询条件中直接下推 `WHERE kb_id = ANY(:kb_ids) AND security_level <= :max_level`。
3. **模型无关 + 内网推理就绪（vLLM / Ollama）**：应用层与模型层通过 OpenAI 兼容协议解耦；开发演示可走云端 API，内网私有化交付仅改 `.env` 即可切至内网 **vLLM / Ollama**（LLM + Embedding + Rerank），零代码改动实现完全离线（Air-Gapped）运行。
4. **全链路合规审计与写权限最小化**：每一次登录、文档上传/删除、问答检索命中片段、Text2SQL 生成语句、高危操作审批均留痕可追溯（含 `X-Request-ID`、操作人、耗时、结果与脱敏日志）；AI 引擎对业务库仅持只读连接，核心写操作收口到强事务业务服务。

### 1.2 一句话 JTBD

> 当企业内部员工（客服/运营/研发/管理层）与 IT 交付团队需要一套**私有化自托管、数据不出内网**的企业 AI 知识库与业务副驾驶时，希望通过 **Huida v2（Java 业务治理 + Python 纯 AI 引擎）** 在内网统一完成按部门与密级硬隔离的 Hybrid RAG 溯源问答、安全只读 Text2SQL 数据分析、内部业务工单查询与大额操作人工审批（HITL），从而实现**零越权泄密、强事务一致、一键切换本地 vLLM/Ollama 模型与低成本容器化交付**。

### 1.3 现状核验与差距盘点（已实测）

| 模块 / 资产 | 现有状态 | 实测结论 / 关键缺口 |
| :--- | :--- | :--- |
| 历史命名残留（全仓审计） | ✅ Phase 0 已清零 | 原 68 处 `kb_qa` / `kb-qa` / `kbqa` / `AskNest` 已全部统一为 `huida` |
| 本地工具链核验 | ✅ Python 3.12（`pytest` 34 passed、`ruff` 0 error）、JDK 17.0.12 LTS、Maven 3.10.3、Node 22、pnpm 11 | 本地最高 JDK 为 **17 LTS**（Dockerfile 用 Temurin 21），因此 `gateway-java/pom.xml` 将 `<java.version>` 设为 `17`（Spring Boot 3.4 原生基线，同时兼容 JDK 17 本地与 JDK 21 容器）；`pyproject.toml` 将 `requires-python` 收紧为 `>=3.12`（`retry.py` 使用 PEP 695 语法） |
| 业务与权限 Schema（`src/huida/db/schema.sql` & `src/huida/db/agent_biz_schema.sql`） | ⚠️ 当前 `agent_biz_schema.sql` 含 SaaS `tenants` 表，`documents` 缺 `security_level` | 需重构为单企业内部模型：用 `departments`（`public`/`rd_dept`/`ops_dept`/`finance_dept`/`hr_dept`）替代 `tenants`；`products`/`orders`/`approval_tasks` 改按 `department_code` 归属；`documents` 增补 `security_level`（`1=public, 2=internal, 3=confidential`）；`approval_tasks` 补部分唯一索引防并发重单 |
| Java 业务与治理核心（`gateway-java/`） | ⚠️ 仅有内存用户、内存限流与 v1 RAG 透传 | 需引入 HikariCP JDBC + Reactive Redis，落地部门/密级 RBAC、Reactive Redis Lua 限流、`X-Request-ID` MDC、合规审计、订单/库存/审批读写与 **`SELECT ... FOR UPDATE` 退款悲观锁**、内部签名 API（`/internal/v1/*`）与 v2 SSE 透传 |
| Python AI 引擎（`src/huida/`） | ✅ v1 Hybrid RAG + 40 题 RAGAS 消融已就绪 | 需补齐：RAG 检索层 `security_level <= :max_level` 前置硬过滤、`vllm`/`ollama` OpenAI 兼容私有化 Provider 路由、`sql_guard.py` 部门数据权限 AST 注入与只读白名单（≥15 单测）、`readonly_analyst` 自愈执行器、LangGraph HITL 与 SSE 断连止损 |
| MCP Server（`mcp_server/server.py`） | ⚠️ 3 个同步直连 DB 的雏形工具（含 `tenant_id`） | 去掉 `tenant_id` 与直连 DB，改为异步 `httpx.AsyncClient` 桥接 Java 内部业务 API（按 `department_code` / `allowed_departments` 鉴权） |
| 前端与迁入生态（`web/`、`packages/widget/`、`packages/cli/`、`docs-site/`） | 📦 源码已迁入 | `web/` 缺 Agent 副驾驶与审批台；`packages/widget/package.json` 仍引用 `@huida/common`；`packages/cli/package.json` 仍引用 `@ai-chat-backend/core`；`docs-site/` 为旧骨架 |
| 本地运行前置条件 | ⚠️ 待准备 | 本地无 `.env` 且 Docker daemon 未启动；L1/L2 单测与 Mock 集成测试可离线跑通，L3 真库联调与 `EXPLAIN (ANALYZE, BUFFERS)` 需先启动 `infra/docker-compose.yml` 并配 `.env` |

---

## 2. 范围三清单

| 级别 | 范围定义 |
| :--- | :--- |
| **P0 必须交付** | 0. **Phase 0（前置去 `kb_qa` 纯重构）**：全仓清零 `kb_qa`/`kb-qa`/`kbqa`/`AskNest`（`[迁移] src/huida/`、`com.huida.gateway` + Java 17 兼容、Docker/DB 默认名、`@huida/sdk`、`[迁移] packages/uni_modules/huida-chat/`、`web/` 与文档），全量回归绿灯<br>1. **Phase 1（单企业权限模型 + Java 业务/悲观锁 + Python Safe Text2SQL & 私有化模型适配）**：重构业务 Schema 去 `tenants` 改 `departments` + `documents.security_level`；Java 侧 Reactive Redis Lua 限流 + `X-Request-ID` MDC + 部门/密级 RBAC + 审计日志 + 订单/库存/审批读写 + **Java `SELECT ... FOR UPDATE` 退款悲观锁** + `/internal/v1/*` 内部签名 API + `EXPLAIN (ANALYZE, BUFFERS)` 笔记；Python 侧 RAG 密级前置硬过滤 + `local_openai`（vLLM/Ollama 私有化切换）+ `sql_guard.py` 只读与部门权限 AST 注入（≥15 单测）+ `readonly_analyst` 自愈执行器<br>2. **Phase 2（MCP 桥接 Java + Python LangGraph HITL + Java 审批与 SSE 止损）**：`mcp_server/server.py` 异步 `httpx` 对接 Java `/internal/v1/*`；Python LangGraph 多智能体图（RAG + Text2SQL + MCP）+ `AsyncPostgresSaver` + `interrupt()`/`Command(resume)` + SSE `request.is_disconnected()` 止损；Java 侧 `/api/gateway/agent/stream`（WebFlux 零缓冲 SSE 透传）与 `/api/gateway/approvals/**`（先短事务锁单落定再调 Python `/internal/v1/agent/resume`）<br>3. **Phase 3（可观测 + 30 题企业内网评测 + 前端审批台 + Widget/CLI 融合）**：Langfuse / 本地结构化 Trace；30 题 Agent 评测集（改为企业部门权限隔离与安全对抗场景）与报告；`web/` Agent 副驾驶（带密级/部门上下文）与审批台；`packages/widget/` 与 `packages/cli/` 去旧依赖适配新接口<br>4. **Phase 4（私有化容器编排 + CI 门禁 + VitePress 文档站）**：多阶段 `Dockerfile.api` & `gateway-java/Dockerfile`、默认双后端 `docker-compose.yml`（含可选 Ollama 本地推理 profile 注释示例）、Nginx SSE 零缓冲核验、GitHub Actions CI（Java+Python+Web+Packages+Docs）、`docs-site/` VitePress v2 私有化文档站 |
| **P1 体验增强** | 1. `web/` Agent 副驾驶内置 Text2SQL 结果 ECharts 图表渲染与文档上传密级选择器<br>2. Java 网关预留 OIDC / 企业微信 / 钉钉 SSO 扩展接口骨架（`IdentityProviderAdapter`）<br>3. GitHub Pages 自动部署工作流与 3 分钟内网演示脚本 |
| **Explicit No-Go（明确不做）** | 1. **彻底不做 SaaS 多租户（`tenants` / 计费套餐 / 租户注册流）**：一企一部署，保持架构聚焦与极简<br>2. **不在 Phase 0 夹带业务功能改动**：纯改名原子提交，随时可无痛回滚<br>3. **不让 Python 直接写业务表（`orders`/`approval_tasks`）**：业务写事务唯一收口在 Java 服务<br>4. **不引入真实支付通道或第三方外部 SaaS 强依赖**：可观测（Langfuse）支持自托管或本地 JSON 审计降级，离线环境零外部网络调用即可运行<br>5. **不引入 Nacos / Eureka / Kubernetes**：单企业私有化以 Docker Compose 轻量化交付为准 |

---

## 3. 总体架构图（单企业内网私有化 · Java 业务治理 + Python 纯 AI 引擎）

```mermaid
flowchart TB
    subgraph Boundary["企业内网边界（Private On-Prem / VPC，数据不出内网）"]
        subgraph Clients["企业内部多端接入层"]
            Web["web/ Vue 3 + Naive UI\n知识库(含密级) | 溯源问答 | 检索调试 | 评测看板 | Agent副驾驶 & 审批台"]
            Widget["packages/widget/ Shadow DOM 内嵌挂件\n(一行嵌入企业 OA / ERP / 客服后台)"]
            CLI["packages/cli/ @huida/cli\n内网文档批量灌库工具"]
        end

        Nginx["Nginx (proxy_buffering off)\nSSE 零缓冲反代 + TLS 终结 + 静态托管"]

        subgraph JavaBiz["Java 业务与安全治理核心 gateway-java/（Spring Boot 3.4 WebFlux :8090）"]
            JavaEdge["网关与安全层（非阻塞 WebFlux）\nJWT/RBAC | 派生 allowed_departments & max_security_level\nX-Request-ID MDC | Reactive Redis Lua 限流 | 合规审计 | WebClient SSE 透传"]
            JavaTx["业务与交易层（boundedElastic + HikariCP 短事务）\n部门/商品/订单/审批工单 CRUD\n退款 SELECT ... FOR UPDATE 悲观锁 + BigDecimal + 幂等唯一索引"]
            JavaInternal["内部签名 API /internal/v1/*（X-Internal-Token）\norders | inventory | refunds/draft"]
        end

        subgraph PyAI["Python 纯 AI 引擎 src/huida/（FastAPI + Python 3.12 :8000）"]
            PyRAG["Hybrid RAG 引擎\nOCR/分块 | pgvector + BM25 + RRF + Rerank\n前置 ACL 硬过滤: kb_id IN (...) AND security_level <= max_level"]
            PyT2S["Safe Text2SQL 引擎\nsql_guard (只读白名单 + 强制 department_code IN 权限注入)\nreadonly_analyst 只读连接池 + 错误自愈重试"]
            PyAgent["LangGraph 多智能体编排 + HITL\nIntent Router → RAG / Text2SQL / MCP → interrupt() / resume"]
            PyProvider["Model Provider 抽象层（OpenAI 兼容）\n开发: 云端 API  |  内网私有化: vLLM / Ollama（零代码切换）"]
        end

        MCP["mcp_server/server.py (:8020)\nFastMCP + 异步 httpx 桥接 Java /internal/v1/*"]

        subgraph Storage["内网数据与推理基础设施"]
            PG["ParadeDB / PostgreSQL 18 (huida-pg :5433)\nAI 域表 + Checkpoints (Python 写)\n业务 4 表 (Java 独占写 / Python readonly_analyst 只读)"]
            Redis["Redis 7 (huida-redis :6379)\nJava Reactive Lua 原子限流"]
            LocalLLM["内网推理服务（可选私有化部署）\nvLLM / Ollama (DeepSeek / Qwen / BGE)"]
        end
    end

    Web & Widget & CLI --> Nginx --> JavaEdge
    JavaEdge -->|"Reactive Lua"| Redis
    JavaEdge -->|"短事务审批/查询"| JavaTx
    JavaEdge -->|"WebClient SSE + X-Internal-Token + 部门/密级头"| PyRAG
    JavaEdge -->|"WebClient SSE + /internal/v1/agent/resume"| PyAgent
    JavaTx -->|"HikariCP FOR UPDATE"| PG
    JavaInternal --> JavaTx
    PyAgent --> PyRAG
    PyAgent --> PyT2S
    PyAgent --> MCP
    PyRAG & PyT2S & PyAgent --> PyProvider
    PyProvider -.->|"内网私有化"| LocalLLM
    MCP -->|"异步 httpx + X-Internal-Token"| JavaInternal
    PyT2S -->|"readonly_analyst 只读池"| PG
    PyRAG -->|"AI 域表"| PG
    PyAgent -->|"AsyncPostgresSaver"| PG
```

---

## 4. 企业级权限模型与跨服务核心契约

### 4.1 组织角色与密级权限体系（替代 SaaS 多租户）

| 角色（Role） | 可访问部门（`allowed_departments`） | 最高密级（`max_security_level`） | 审批与管理权限 |
| :--- | :--- | :---: | :--- |
| `ROLE_ADMIN`（企业管理员） | `["*"]`（全部部门） | `3`（机密 `confidential`） | 全部知识库、全局审计日志、批准/驳回所有审批单 |
| `ROLE_OPS_MANAGER`（运营/售后主管） | `["public", "ops_dept"]` | `2`（内部 `internal`） | 运营/售后知识库与订单数据、批准/驳回本部门退款审批单 |
| `ROLE_RD_USER`（研发员工） | `["public", "rd_dept"]` | `2`（内部 `internal`） | 研发/公共知识库检索、仅查本部门授权业务数据 |
| `ROLE_FINANCE`（财务专员） | `["public", "finance_dept", "ops_dept"]` | `3`（机密 `confidential`） | 财务制度 + 订单报表只读分析 + 财务复核审批 |
| `ROLE_STAFF`（普通员工） | `["public"]` | `1`（公开 `public`） | 仅公共知识库问答，禁止越权检索内部/机密文档与业务报表 |

- **文档密级字段（`documents.security_level`）**：`SMALLINT NOT NULL DEFAULT 1`（`1=public`、`2=internal`、`3=confidential`），配合 `knowledge_bases.department_code` 实现双维度前置硬过滤。
- **内部透传安全头（Java → Python / MCP）**：
  - `X-Request-ID`：全链路追踪 ID；
  - `X-Internal-Token`：内部共享密钥恒定时间签名比对，防绕过 Java 网关伪造权限头；
  - `X-User-Id`、`X-User-Role`、`X-Allowed-Departments`（逗号分隔或 `*`）、`X-Max-Security-Level`（`1|2|3`）：全部由 Java 从 JWT 派生并强制覆盖。

### 4.2 大额退款 HITL 跨服务状态机（资金安全优先）

1. **发起草稿**：员工经 Java `/api/gateway/agent/stream` 发起售后退款请求 → Python LangGraph 先走 RAG 检索本企业售后制度（受 `allowed_departments` + `max_security_level` 硬过滤）→ 再经 MCP 调用 Java `POST /internal/v1/refunds/draft`（带 `X-Internal-Token` 与 `allowed_departments`）→ Java `@Transactional` 短事务 `SELECT ... FOR UPDATE` 锁 `orders` 行校验部门归属与状态：
   - 金额 `< 200`：直接流转 `refunded`；
   - 金额 `>= 200`：流转 `refund_pending` + 写入 `approval_tasks(status='pending')`（受部分唯一索引幂等保护）→ 返回 `approval_id` → Python `AsyncPostgresSaver` 保存状态并 `interrupt()` 推送 `approval_required` SSE 事件。
2. **人工审批恢复**：管理员/运营主管在审批台点击批准/驳回 → 请求发往 Java `POST /api/gateway/approvals/{id}/resolve` → **Java 先在 `boundedElastic` 短事务内 `FOR UPDATE` 锁定 `approval_tasks` + `orders`，校验审批人角色与部门权限后原子完成状态落定** → 事务提交后再由 `WebClient` 调 Python `POST /internal/v1/agent/resume` 驱动 `Command(resume=...)` 生成面向用户的终态答复并写入审计日志。

---

## 5. 分阶段详细技术设计

### Phase 0（前置切片）：全仓去除 `kb_qa` / `AskNest`，统一 `huida` 命名空间
> 纯重构，严禁夹带业务逻辑改动。
- **Python**：已迁移至 `src/huida/`，更新 `tests/`、`eval/`、`mcp_server/`、`pyproject.toml`（`requires-python = ">=3.12"`）、`Dockerfile.api`；
- **Java**：`gateway-java/pom.xml`（`groupId=com.huida`、`artifactId=huida-service`、`<java.version>17</java.version>` 兼容本地 JDK 17 与容器 JDK 21）、包名 `com.kbqa.gateway` → `com.huida.gateway`、`application.yml` 与单测；
- **基础设施与多端**：`docker-compose.yml`、`infra/docker-compose.yml`、`.env.example`、`@huida/sdk`、`[迁移] packages/uni-chat/HuidaChat.vue`、`[迁移] packages/uni_modules/huida-chat/`、`web/` 引用与文档全部清零旧命名。

### Phase 1（Week 5）：单企业权限模型 + Java 治理与退款悲观锁 + Python Safe Text2SQL & 私有化模型（High Risk）
- **单企业数据模型升级（Expand-Only）**：
  - `[迁移] src/huida/db/schema.sql`：`documents` 增补 `security_level SMALLINT NOT NULL DEFAULT 1`（及兼容 `ALTER TABLE ... ADD COLUMN IF NOT EXISTS`）；
  - `[迁移] src/huida/db/agent_biz_schema.sql`：去除 SaaS `tenants` 表，改为企业内部 `departments` 表（`public` / `rd_dept` / `ops_dept` / `finance_dept` / `hr_dept`）；`products`、`orders`、`approval_tasks` 改按 `department_code` 关联与建复合索引；增补 `uq_approval_pending_target` 部分唯一索引防并发重单；`readonly_analyst` 仅授 `SELECT ON departments, products, orders`。
- **Java 业务与治理核心（`gateway-java/`）**：
  - 引入 HikariCP JDBC + Reactive Redis；升级 `RbacUserStore` 支持部门集合与最高密级；
  - `RequestTraceFilter`（`X-Request-ID` MDC/响应头透传）+ `@RestControllerAdvice` 统一脱敏错误信封；
  - **Reactive Redis 令牌桶原子 Lua 限流**（替代内存限流，≤200ms 超时降级）；
  - **订单/库存/退款悲观锁服务**：`BigDecimal` + `@Transactional(rollbackFor = Exception.class)` + `SET LOCAL lock_timeout = '3000ms'` + `SELECT ... FOR UPDATE` + `Schedulers.boundedElastic()`，暴露内部签名接口 `/internal/v1/orders/{orderNo}`、`/internal/v1/products/inventory`、`/internal/v1/refunds/draft`；
  - 产出 `[新增] docs/notes/sql-explain-tuning.md`（真实 `EXPLAIN (ANALYZE, BUFFERS)` 索引与行锁调优对比）。
- **Python 纯 AI 引擎（`[迁移] src/huida/`）**：
  - **配置、日志与私有化模型适配**：补齐 `readonly_database_url`、`java_biz_base_url`、`internal_api_token`、`mcp_server_url`、`sql_statement_timeout_ms`、以及 `local_openai`（vLLM / Ollama 内网 OpenAI 兼容端点，支持一键离线切换 LLM / Embedding / Rerank）；新增 `X-Request-ID` 结构化脱敏日志与内部签名校验；
  - **RAG 文档密级前置硬过滤**：在 `DatabaseRepository` 稠密向量检索与 BM25 检索 SQL 中前置注入 `d.security_level <= :max_security_level`（默认兼容 `3` 或按入参下推），防越权召回；
  - **`sql_guard.py` 只读白名单 + 部门数据权限 AST 注入（≥15 单测）**：升级 `validate_readonly_sql(raw_sql, *, allowed_departments: list[str], max_limit: int = 100)`，覆盖单语句、只读 SELECT/UNION、危险节点与函数黑名单、表白名单（`departments`/`products`/`orders`，禁 `pg_catalog`/`information_schema`/`qa_logs`/`approval_tasks`）、非管理员自动对全部 `exp.Select`（主查询/JOIN/CTE/子查询/UNION）以 `Paren` 包裹注入 `department_code IN (...)`、`LIMIT` 上限钳制；
  - **`executor.py` 只读自愈执行器**：仅用 `READONLY_DATABASE_URL` + `AsyncConnectionPool` + `SET LOCAL TRANSACTION READ ONLY` + 5s `statement_timeout` + 脱敏错误自愈重试（上限 2 次）。

### Phase 2（Week 6）：MCP 桥接 Java + Python LangGraph HITL + Java 审批与 SSE 止损（High Risk）
- **`mcp_server/server.py`**：异步 `httpx.AsyncClient` 桥接 Java `/internal/v1/*`（透传 `X-Request-ID` / `X-Internal-Token` / `X-Allowed-Departments`），零直连数据库；
- **Python LangGraph（`[迁移] src/huida/agent/`）**：意图路由 + RAG（带密级/部门硬过滤）+ Text2SQL（带部门权限注入）+ MCP + `AsyncPostgresSaver` + `interrupt()`/`Command(resume)` + `step_count <= 8`；暴露 `POST /api/v1/agent/stream` 与内部 `POST /internal/v1/agent/resume`；`agent/stream` 与 `chat/stream` 补齐 `await request.is_disconnected()` 断连即停止损；
- **Java 网关 v2 编排**：新增 `POST /api/gateway/agent/stream`（WebFlux `Flux<DataBuffer>` 零缓冲 SSE 透传 + 部门/密级头注入）、`GET /api/gateway/approvals`（`pageSize <= 100`）、`POST /api/gateway/approvals/{id}/resolve`（校验角色与部门归属 → **先短事务 `FOR UPDATE` 落定订单与审批单** → 事务外非阻塞调 Python `/internal/v1/agent/resume`）。

### Phase 3（Week 7）：可观测 + 30 题内网评测 + 前端审批台与旧资产融合
- **可观测与合规审计**：惰性接入 Langfuse（支持自托管地址 `LANGFUSE_HOST`，未配 Key 时静默降级为本地结构化审计日志，保障内网离线零外连）；
- **30 题 Agent 评测集（`eval/`）**：围绕**单企业内网场景**重构并扩充至 30 题（6 制度 RAG 含密级隔离/拒答 + 8 Text2SQL 部门经营分析 + 6 MCP 查单/库存/小额退 + 5 混合 HITL 审批 + 5 安全对抗：跨部门越权查密级/查订单、DDL/DML 注入、`OR 1=1`、系统表探针、多语句拼接），新增 `[新增] eval/run_agent_eval.py` 产出评测报告；
- **前端 `web/`**：新增 `/agent/copilot`（Agent 副驾驶、SSE 轨迹、角标溯源、SQL 表格/图表、内联 HITL 审批卡）与 `/agent/approvals`（审批工作台），文档上传支持选择密级标签；
- **旧 `huida` 资产融合**：`packages/widget/` 移除 `@huida/common` 改接 `@huida/sdk`（保留 Shadow DOM + 双主题 + 双语）；`packages/cli/` 移除 `@ai-chat-backend/core` 统一 `@huida/cli` / `huida-cli` 支持按部门/密级批量灌库。

### Phase 4（Week 8）：私有化容器编排 + CI 门禁 + VitePress 文档站
- **容器化与内网离线交付**：多阶段 `Dockerfile.api`（非 root）+ `gateway-java/Dockerfile`；`docker-compose.yml` 默认编排 `paradedb + redis + gateway(Java) + api(Python) + mcp + web`（并附可选内网 Ollama 推理配置说明）；核验 `web/nginx.conf` SSE 零缓冲（`proxy_buffering off` / `proxy_cache off` / `gzip off`）；
- **GitHub Actions CI**：并行 `java-ci` + `python-ci` + `frontend-ci` + `governance-ci` + `docs-ci`；
- **VitePress 文档站（`docs-site/`）**：更新为 Huida v2 **单企业私有化双后端架构**、权限与安全白皮书（RBAC + 密级 ACL + 离线 vLLM/Ollama）、双量化评测报告、`<script>` 内嵌指南、`huida-cli` 手册与 3 分钟演示脚本。

---

## 6. 高风险链路与安全容错矩阵（High Risk）

| 链路 | 风险点 | 强制防护措施 | 验收门禁 |
| :--- | :--- | :--- | :--- |
| **Phase 0 全仓改名** | 跨 Python/Java/TS/Docker 漏改断链 | 分组迁移 + `git grep` 清零 + 全栈测试构建回归 | `git grep` 0 残留 + 全栈测试全绿 |
| **文档密级与部门 ACL** | 低权限员工通过语义检索套出机密/跨部门文档 | Java 服务端从 JWT 派生部门与最高密级 + ParadeDB 检索阶段 SQL 前置硬过滤 | 跨部门/越密级检索单测 0 泄漏 |
| **跨服务内部边界** | 绕过 Java 网关伪造权限头 | `X-Internal-Token` 恒定时间比对 + 显式超时 + 仅 Nginx 暴露外部入口 | 缺/错内部签名返回 `401/403` |
| **Java 退款悲观锁 & WebFlux** | 并发双退、EventLoop 阻塞、大事务耗尽连接池、浮点误差 | `FOR UPDATE` + `lock_timeout` + `BigDecimal` + `@Transactional(rollbackFor = Exception.class)` 调度到 `boundedElastic` + **事务外调 Python** + 部分唯一索引 | 并发竞态仅 1 次成功；零 `.block()` |
| **Java Reactive Redis 限流** | 先读后写竞态、Redis 故障拖垮服务 | 原子 Lua 脚本 + ≤200ms 超时 + 故障降级告警 | 突发压测精确触发 `429`；断连可用 |
| **Python Safe Text2SQL** | SQL 注入、跨部门越权（`OR 1=1`/JOIN/CTE/UNION）、系统表探针、OOM | `sqlglot` AST 只读白名单 + `Paren` 包裹注入 `department_code IN (...)` + `LIMIT` 钳制 + 危险函数黑名单 + `readonly_analyst` + 5s 超时 | ≥ 15 条安全单测全绿 + 对抗集 100% 拦截 |
| **LangGraph HITL & SSE 止损** | 客户端断连后台空烧 Token、死循环、越权审批 | WebFlux 取消信号 + FastAPI `request.is_disconnected()` + `step_count <= 8` + 审批校验角色/部门与幂等状态机 | 断连中止单测 + 审批恢复/越权测试全绿 |

---

## 7. 兼容性与回滚策略

1. **Phase 0 原子先行**：纯去 `kb_qa` 改名独立提交，可一键 `git revert`。
2. **离线/云端双模平滑切换**：`local_openai`（vLLM/Ollama）与云端多 Provider 共存于统一抽象层；Langfuse 无 Key 静默降级为本地审计，确保企业纯内网零外网依赖也能完整运行。
3. **数据库 Expand-Only 迁移**：`schema.sql` 与 `agent_biz_schema.sql` 均采用幂等 `IF NOT EXISTS` 语句；保留既有 `/api/v1/*` 契约确保 40 题 RAG 消融可复现。
