# Huida（慧答）v2 整体规划、单企业私有化架构与阶段性里程碑

> **版本**：v2.0 单企业私有化双后端基线（最后校准：2026-12-13）
> **仓库定位**：**面向单企业内网私有化部署与一行嵌入的 AI 知识库与业务副驾驶旗舰平台**（Java 业务安全治理 + Python 纯 AI 引擎解耦，支持开发期云端多模型与内网私有化 vLLM / Ollama 零代码切换）。
> **执行细则与微任务总控**：[.agents/changes/huida-v2-roadmap/proposal.md](../.agents/changes/huida-v2-roadmap/proposal.md) & [tasks.md](../.agents/changes/huida-v2-roadmap/tasks.md)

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

## 二、 品牌统一与资产清单

| 模块 / 目录 | 职责与技术栈 | 当前状态 | 后续整合动作 |
| :--- | :--- | :--- | :--- |
| `src/huida/` | Python 3.12 + FastAPI 纯 AI 引擎（Hybrid RAG + Safe Text2SQL + LangGraph HITL） | ✅ Phase 0 改名完成，34 条单测 + 40 题 RAGAS 消融已验证 | **Phase 1–2**：补齐密级 ACL 硬过滤、`local_openai`、部门权限 Text2SQL 与 LangGraph HITL |
| `gateway-java/` | Java 17/21 + Spring Boot 3.4 WebFlux 企业业务与安全治理核心 | ✅ Phase 0 改名完成，4 条网关单测通过 | **Phase 1–2**：接入 HikariCP + Reactive Redis Lua 限流、退款悲观锁、`/internal/v1/*` 与 v2 SSE/审批路由 |
| `mcp_server/server.py` | 独立 FastMCP Streamable HTTP 业务桥接服务（`:8020`） | 📦 雏形已就位 | **Phase 2**：去掉直连 DB，改为异步 `httpx` 桥接 Java 内部签名 API |
| `web/` | Vue 3.5 + Naive UI 管理后台与人工审批台（`:8088`） | ✅ v1 4 个 RAG 页面构建通过 | **Phase 3**：新增 Agent 副驾驶、人工审批工作台与文档密级上传标签 |
| `packages/sdk/` & `packages/uni_modules/huida-chat/` | `@huida/sdk` 跨端 SDK 与 uni-app 标准插件 | ✅ Phase 0 统一为 `huida` 命名 | **Phase 3**：供 `packages/widget/` 与多端复用 |
| `packages/widget/` | Vue 3 Shadow DOM 样式隔离嵌入式 Web 挂件 | 📦 源码已迁入（原含旧依赖） | **Phase 3**：移除 `@huida/common`，改接 `@huida/sdk` 流式接口，保留 Shadow DOM / 双主题 / 双语 |
| `packages/cli/` | 知识库批量灌库 CLI 工具 | 📦 源码已迁入（原含旧依赖） | **Phase 3**：移除 `@ai-chat-backend/core`，统一 `@huida/cli` / `huida-cli`，支持按部门与密级批量灌库 |
| `docs-site/` | VitePress 开源文档站 | 📦 骨架已迁入 | **Phase 4**：更新为 Huida v2 单企业私有化架构、权限白皮书、双评测报告、嵌入指南与 Docker 手册 |

---

## 三、 五阶段演进里程碑（Phase 0 → Phase 4）

### Phase 0（✅ 已完成）：全仓去 `kb_qa` / `AskNest` 品牌与命名空间统一
- [x] `src/kb_qa/` → `src/huida/`，`pyproject.toml` 收紧 `requires-python = ">=3.12"`；
- [x] `gateway-java/` 迁移为 `com.huida.gateway`（`com.huida:huida-service`，兼容 JDK 17/21）；
- [x] Docker Compose / `.env.example` / SDK / uni-app / Web / 文档全部清零旧命名（`git grep` 0 残留，Python/Java/Web 全绿）。

### Phase 1（进行中）：单企业权限模型 + Java 治理与退款悲观锁 + Python Safe Text2SQL & 私有化模型
- **单企业 Schema 重构**：移除 SaaS `tenants`，落地 `departments` + `documents.security_level` + `approval_tasks` 防重部分唯一索引；
- **Java 侧（`gateway-java/`）**：接入 HikariCP + Reactive Redis 原子 Lua 令牌桶限流 + `X-Request-ID` MDC + 统一脱敏异常信封 + 订单/库存/退款 `SELECT ... FOR UPDATE` 悲观锁（`BigDecimal` + 短事务调度至 `boundedElastic`）+ 内部签名接口 `/internal/v1/*` + `EXPLAIN (ANALYZE, BUFFERS)` 索引调优笔记；
- **Python 侧（`src/huida/`）**：支持 `local_openai`（vLLM/Ollama 私有化切换）+ RAG 检索期 `security_level` 前置硬过滤 + `X-Request-ID` 结构化日志 + `sql_guard.py` 只读白名单与强制部门权限 AST 注入（≥15 单测）+ `readonly_analyst` 只读自愈执行器。

### Phase 2：MCP 桥接 Java + Python LangGraph HITL + Java 审批与 SSE 止损
- `mcp_server/server.py` 改为异步 `httpx` 桥接 Java `/internal/v1/*`（零业务表直写）；
- `src/huida/agent/` 编排统一多智能体图（RAG + Text2SQL + MCP）+ `AsyncPostgresSaver` + ≥200 元 `interrupt()` / `Command(resume=...)` + SSE `request.is_disconnected()` 断连即停止损；
- `gateway-java/` 补齐 `/api/gateway/agent/stream`（WebFlux 零缓冲 SSE 透传）与 `/api/gateway/approvals/**`（先短事务 `FOR UPDATE` 落定订单与审批单，事务提交后再调 Python `/internal/v1/agent/resume`）。

### Phase 3：离线可观测 + 30 题内网评测 + 前端审批台与旧资产融合
- 接入 Langfuse（支持内网自托管，离线自动降级为本地结构化审计日志）；
- 将 `eval/agent_eval_cases.jsonl` 扩充至 **30 题**（覆盖部门/密级权限隔离、Text2SQL、MCP、HITL 与安全对抗），产出《Agent 离线评测报告》；
- `web/` 新增 Agent 副驾驶、人工审批工作台与文档密级上传；完成 `packages/widget/` 与 `packages/cli/` 去旧依赖适配。

### Phase 4：私有化双后端容器化 + CI 门禁 + VitePress 文档站
- 多阶段 `Dockerfile.api`（非 root）+ `gateway-java/Dockerfile` + 默认双后端 `docker-compose.yml`（含内网 Ollama 接入示例）+ Nginx SSE 零缓冲配置（`proxy_buffering off`）；
- 落地 GitHub Actions 全栈 CI（Java + Python + Web/Packages + AI 治理 + Docs）；
- 更新 `docs-site/` VitePress 文档并发布 GitHub Pages，输出 3 分钟内网全闭环演示脚本。

---

## 四、 工程治理红线

1. **单一写源**：业务表（`departments` / `products` / `orders` / `approval_tasks`）写权限唯一收口在 Java `@Transactional` 短事务；Python 对业务表仅持 `readonly_analyst` 只读连接。
2. **WebFlux 与 asyncio 零阻塞**：Java Reactor 线程严禁 `.block()`，阻塞 JDBC 显式调度至 `Schedulers.boundedElastic()`；Python `async def` 路由严禁同步阻塞 IO，流式响应必检 `request.is_disconnected()`。
3. **跨服务零信任边界**：Java ↔ Python / MCP 间强制校验 `X-Internal-Token` 恒定时间签名，权限头（`X-Allowed-Departments`、`X-Max-Security-Level`）仅由 Java 从 JWT 服务端派生。
