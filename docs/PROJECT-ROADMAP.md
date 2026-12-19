# Huida（慧答）v2 整体规划、单企业私有化架构与阶段性里程碑

> **版本**：v2.0 单企业私有化双后端基线（✅ **Phase 0–4 共 29/29 项已 100% 收官并归档**｜最后校准：2026-12-13）
> **语言范围**：v2 管理后台明确中文单语；保留 Naive UI locale 基础设施，不新增业务翻译。
> **仓库定位**：**面向单企业内网私有化部署与一行嵌入的 AI 知识库与业务副驾驶旗舰平台**（Java 业务安全治理 + Python 纯 AI 引擎解耦，支持开发期云端多模型与内网私有化 vLLM / Ollama 零代码切换）。
> **归档执行总控**：[.agents/changes/archive/2026-12-13_huida-v2-roadmap/proposal.md](../.agents/changes/archive/2026-12-13_huida-v2-roadmap/proposal.md) & [tasks.md](../.agents/changes/archive/2026-12-13_huida-v2-roadmap/tasks.md)
> **v2.1 执行计划**：[DEVELOPMENT-PLAN.md](./DEVELOPMENT-PLAN.md)

---

## 一、 核心架构原则（对标 Onyx / RAGFlow / MaxKB 私有化实践）

1. **一企一实例内网私有化（无 SaaS 多租户包袱）**：
   - 物理隔离由独立容器化部署保障（数据不出内网），彻底移除 SaaS 多租户 `tenants`/`tenant_id`；
   - 企业内部采用 **组织部门 RBAC（`department_code`：`public` / `rd_dept` / `ops_dept` / `finance_dept` / `hr_dept`）+ 文档密级 ACL（`security_level`：`1=公开 / 2=内部 / 3=机密`）**，并在数据库检索期执行 **前置硬过滤（Pre-filtering）**，严防普通员工通过问答套出敏感资料。
2. **Java 业务安全治理 + Python 纯 AI 引擎双后端解耦**：
   - **Java（`gateway-java/`，Spring Boot 3.4 + WebFlux + JDK 17/21，`:8090`）**：统一入口 BFF、JWT/RBAC、部门与密级上下文派生、Reactive Redis 原子 Lua 限流、合规审计、WebClient 零缓冲 SSE 透传，以及**独占核心业务表（`departments` / `products` / `orders` / `approval_tasks`）写事务与退款 `SELECT ... FOR UPDATE` 悲观锁**；
   - **Python（`src/huida/`，FastAPI + Python 3.12，`:8000`）**：**纯粹做 AI 调用、检索算法与多智能体编排**（OCR/分块、Hybrid RAG + 密级 ACL 前置过滤、Safe Text2SQL 仅持 `readonly_analyst` 只读池、LangGraph HITL、模型抽象层含 `local_openai` vLLM/Ollama 私有化、可观测与双离线评测），通过异步 `mcp_server/server.py` 桥接 Java 内部签名 API（`/internal/v1/*`）。
3. **离线自托管就绪（Air-Gapped Ready）**：
   - 模型层 OpenAI 兼容协议一键切换内网 **vLLM / Ollama**；可观测（Langfuse）支持自托管，未配置或离线时自动降级为本地结构化审计日志，零外网强依赖。

---

## 二、 品牌统一与资产清单（✅ 全部收官）

| 模块 / 目录 | 职责与技术栈 | 当前状态 | 交付成果 |
| :--- | :--- | :--- | :--- |
| `src/huida/` | Python 3.12 + FastAPI 纯 AI 引擎（Hybrid RAG + Safe Text2SQL + LangGraph HITL） | ✅ Phase 0–4 收官 | 密级 ACL 前置过滤、`local_openai` 私有化路由、`sqlglot` 部门权限重写、`AsyncPostgresSaver` HITL 与断连止损（98 Pytest 全绿） |
| `gateway-java/` | Java 17/21 + Spring Boot 3.4 WebFlux 企业业务与安全治理核心 | ✅ Phase 0–4 收官 | HikariCP + Reactive Redis Lua 限流、`SELECT ... FOR UPDATE` 悲观锁（8 线程并发验证）、`/internal/v1/*` 与 `/api/gateway/{agent,approvals}`（15 JUnit 全绿） |
| `mcp_server/server.py` | 独立 FastMCP Streamable HTTP 业务桥接服务（`:8020`） | ✅ Phase 2 收官 | 移除直连 DB，改为共享 `httpx.AsyncClient` + `ContextVar` 权限透传桥接 Java 内部签名 API |
| `web/` | Vue 3.5 + Naive UI 管理后台与人工审批台（`:8088`） | ✅ Phase 3 收官 | 新增 Agent 副驾驶（SQL/ECharts/内联 HITL 卡片）、人工审批工作台与文档 L1–L3 密级标签上传 |
| `packages/sdk/` & `packages/uni_modules/huida-chat/` | `@huida/sdk` 跨端 SDK 与 uni-app 标准插件 | ✅ Phase 0–3 收官 | 统一 `huida` 命名，供 `packages/widget/` 与 H5/小程序/App/鸿蒙复用 |
| `packages/widget/` | Vue 3 Shadow DOM 样式隔离嵌入式 Web 挂件 | ✅ Phase 3 收官 | 移除旧依赖改接 `@huida/sdk` 流式接口，完整保留 Shadow DOM / 亮暗双主题 / 双语 / UMD 一行嵌入 |
| `packages/cli/` | `@huida/cli` (`huida-cli`) 内网批量灌库 CLI | ✅ Phase 3 收官 | 移除旧依赖，支持按 `--kb-id` 与 `--security-level` 批量导入与检索调试 |
| `docs-site/` | VitePress 开源文档站 | ✅ Phase 4 收官 | 升级为 Huida v2 私有化架构、权限白皮书、双评测与部署手册，构建零死链并配 Pages 工作流 |

---

## 三、 五阶段演进里程碑（Phase 0 → Phase 4｜29/29 100% 完成）

### Phase 0（✅ 已完成 5/5）：全仓去 `kb_qa` / `AskNest` 品牌与命名空间统一
- [x] `src/kb_qa/` → `src/huida/`，`pyproject.toml` 收紧 `requires-python = ">=3.12"`；
- [x] `gateway-java/` 迁移为 `com.huida.gateway`（`com.huida:huida-service`，兼容 JDK 17/21）；
- [x] Docker Compose / `.env.example` / SDK / uni-app / Web / 文档全部清零旧命名（`git grep` 0 残留，Python/Java/Web 全绿）。

### Phase 1（✅ 已完成 8/8）：单企业权限模型 + Java 治理与退款悲观锁 + Python Safe Text2SQL & 私有化模型
- [x] **单企业 Schema 重构**：移除 SaaS `tenants`，落地 `departments` + `documents.security_level` + `approval_tasks` 防重部分唯一索引；
- [x] **Java 侧（`gateway-java/`）**：接入 HikariCP + Reactive Redis 原子 Lua 令牌桶限流 + `X-Request-ID` MDC + 统一脱敏异常信封 + 订单/库存/退款 `SELECT ... FOR UPDATE` 悲观锁（`BigDecimal` + 短事务调度至 `boundedElastic`）+ 内部签名接口 `/internal/v1/*` + ParadeDB 真库 `EXPLAIN (ANALYZE, BUFFERS)` 实测调优笔记；
- [x] **Python 侧（`src/huida/`）**：支持 `local_openai`（vLLM/Ollama 私有化切换）+ RAG 检索期 `security_level` 前置硬过滤 + `X-Request-ID` 结构化日志 + `sql_guard.py` 只读白名单与强制部门权限 AST 注入（25 单测）+ `readonly_analyst` 只读自愈执行器。

### Phase 2（✅ 已完成 6/6）：MCP 桥接 Java + Python LangGraph HITL + Java 审批与 SSE 止损
- [x] `mcp_server/server.py` 改为异步 `httpx` 桥接 Java `/internal/v1/*`（零业务表直写）；
- [x] `src/huida/agent/` 编排统一多智能体图（RAG + Text2SQL + MCP）+ `AsyncPostgresSaver` + ≥200 元 `interrupt()` / `Command(resume=...)` + SSE `request.is_disconnected()` 断连即停止损；
- [x] `gateway-java/` 补齐 `/api/gateway/agent/stream`（WebFlux 零缓冲 SSE 透传）与 `/api/gateway/approvals/**`（先短事务 `FOR UPDATE` 落定订单与审批单，事务提交后再调 Python `/internal/v1/agent/resume` + `retry-resume` 补偿）。

### Phase 3（✅ 已完成 6/6）：离线可观测 + 30 题内网评测 + 前端审批台与旧资产融合
- [x] 接入 Langfuse（支持内网自托管，离线自动降级为本地结构化审计日志）；
- [x] 将 `eval/agent_eval_cases.jsonl` 扩充至 **30 题**（覆盖部门/密级权限隔离、Text2SQL、MCP、HITL 与安全对抗），并支持 `--mode mock`（CI 回归）与 `--mode live`（真双后端端到端评测）；
- [x] `web/` 新增 Agent 副驾驶、人工审批工作台与文档密级上传；完成 `packages/widget/` 与 `packages/cli/` 去旧依赖适配。

### Phase 4（✅ 已完成 4/4）：私有化双后端容器化 + CI 门禁 + VitePress 文档站
- [x] 多阶段 `Dockerfile.api`（非 root）+ `gateway-java/Dockerfile` + 默认双后端 `docker-compose.yml`（含内网 Ollama 接入示例）+ Nginx SSE 零缓冲配置（`proxy_buffering off`）；
- [x] 落地 GitHub Actions 全栈 CI（Java + Python + Web/Packages + AI 治理 + Docs）；
- [x] 更新 `docs-site/` VitePress 文档并配置 GitHub Pages 工作流，输出 [3 分钟内网全闭环演示脚本](./notes/demo-script-3min.md)。

---

## 四、 工程治理红线

1. **单一写源**：业务表（`departments` / `products` / `orders` / `approval_tasks`）写权限唯一收口在 Java `@Transactional` 短事务；Python 对业务表仅持 `readonly_analyst` 只读连接。
2. **WebFlux 与 asyncio 零阻塞**：Java Reactor 线程严禁 `.block()`，阻塞 JDBC 显式调度至 `Schedulers.boundedElastic()`；Python `async def` 路由严禁同步阻塞 IO，流式响应必检 `request.is_disconnected()`。
3. **跨服务零信任边界**：Java ↔ Python / MCP 间强制校验 `X-Internal-Token` 恒定时间签名，权限头（`X-Allowed-Departments`、`X-Max-Security-Level`）仅由 Java 从 JWT 服务端派生。
