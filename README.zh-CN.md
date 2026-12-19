# Huida（慧答）v2 — 单企业内网私有化 AI 知识库与业务副驾驶平台

> English: [README.md](./README.md) · Docs: https://owenyuan-dev.github.io/huida/

> **核心技术栈**：`Java 17/21 + Spring Boot 4.2 WebFlux (业务安全治理 & 唯一写源)` · `Python 3.12 + FastAPI + LangGraph (纯 AI 引擎)` · `ParadeDB (PostgreSQL 18 + pgvector HNSW + Jieba BM25)` · `Redis 7 (Reactive Lua 令牌桶)` · `FastMCP (Streamable HTTP)` · `Vue 3.5 + Naive UI` · `Shadow DOM <script> 挂件` · `uni-app (H5/小程序/App/鸿蒙)` · `VitePress`

**一句话定位**：面向中大型企业内网私有化部署的 **一企一实例 AI 业务副驾驶**——以 **Java WebFlux 独占业务写事务与权限治理、Python FastAPI 专注 Hybrid RAG / Safe Text2SQL / LangGraph HITL 编排** 的双后端解耦架构，支持开发期云端大模型与内网 **vLLM / Ollama (`local_openai`)** 零代码离线切换，并通过一行 `<script>` / `uni-app` 插件嵌入任意业务系统。

---

## 语言范围（v2 明确决策）

- **管理后台 v2 为中文单语**：不新增业务页面英文翻译，不维护双语文案矩阵。
- 保留 Naive UI `locale` / `dateLocale` 基础设施，便于未来版本按需扩展。
- 面向公网挂件与多端 SDK 的英文能力仍保留，但不等于后台全量 i18n。

## 快速导航

- [系统架构与零信任边界](#系统架构与零信任边界)
- [五大核心工程亮点](#五大核心工程亮点)
- [实测数据与双量化评测证据](#实测数据与双量化评测证据)
- [仓库目录与多端生态](#仓库目录与多端生态)
- [本地快速启动与私有化部署](#本地快速启动与私有化部署)
- [30 题 Agent 评测（Mock CI 与 Live 真环境）](#30-题-agent-评测mock-ci-与-live-真环境)
- [文档导航](#文档导航)

---

## 系统架构与零信任边界

```mermaid
flowchart LR
  subgraph Client["多端入口"]
    WEB["web/<br/>Vue 3.5 + Naive UI<br/>副驾驶 / 人工审批台 / 知识库"]
    WIDGET["packages/widget/<br/>Shadow DOM 隔离挂件<br/>UMD 一行嵌入"]
    UNI["packages/uni_modules/<br/>uni-app 6 端（含鸿蒙）"]
    CLI["packages/cli/<br/>huida-cli 批量灌库"]
  end

  subgraph Edge["边缘代理"]
    NGINX["Nginx<br/>proxy_buffering off<br/>/gateway-api/ 零缓冲 SSE"]
  end

  subgraph Core["双后端职责物理隔离（X-Internal-Token 零信任验签）"]
    JAVA["gateway-java/ (:8090)<br/>Spring Boot 4.2 WebFlux<br/>JWT/RBAC + Reactive Lua 限流<br/>业务表唯一写源 + FOR UPDATE 悲观锁"]
    PY["src/huida/ (:8000)<br/>Python 3.12 + FastAPI<br/>Hybrid RAG (密级 ACL 前置过滤)<br/>Safe Text2SQL + LangGraph HITL"]
    MCP["mcp_server/ (:8020)<br/>异步 FastMCP<br/>仅经 httpx 调 Java /internal/v1/*"]
  end

  subgraph Data["数据与模型层（支持 Air-Gapped 离线部署）"]
    PG[("ParadeDB (PG 18)<br/>pgvector HNSW + BM25<br/>业务表 + Checkpoints + readonly_analyst")]
    REDIS[("Redis 7<br/>Reactive Lua 令牌桶")]
    LLM["阿里云百炼 / DeepSeek<br/>或内网 vLLM / Ollama (local_openai)"]
  end

  WEB --> NGINX --> JAVA
  WIDGET --> NGINX
  UNI --> NGINX
  CLI --> PY
  JAVA -->|"短事务 boundedElastic 写库"| PG
  JAVA --> REDIS
  JAVA -->|"WebClient 零缓冲 SSE + 服务端派生权限头"| PY
  PY -->|"只读连接池 readonly_analyst & RAG 检索"| PG
  PY --> MCP -->|"X-Internal-Token"| JAVA
  PY --> LLM
```

### 职责划分铁律

1. **一企一实例内网私有化（无 SaaS 多租户包袱）**：以单企业独立部署实现物理隔离，内部按 **组织部门 RBAC（`department_code`）+ 文档密级 ACL（`security_level`：`L1 公开 / L2 内部 / L3 机密`）** 细粒度管控。
2. **单一写源（Java 唯一写、Python 仅只读）**：核心业务表（`departments` / `products` / `orders` / `approval_tasks`）写事务唯一收口在 Java `@Transactional` 短事务；Python Text2SQL 仅持 `readonly_analyst` 只读连接池，MCP 零直连 DB。
3. **跨服务零信任边界**：Java ↔ Python / MCP 强制恒定时间校验 `X-Internal-Token`；权限上下文（`X-Allowed-Departments`、`X-Max-Security-Level`）仅由 Java 从 JWT 服务端派生，拒绝前端伪造提权。

---

## 五大核心工程亮点

1. **ParadeDB 单库混合检索 + 密级 ACL 前置硬过滤**（[engine.py](./src/huida/retrieval/engine.py)、[repository.py](./src/huida/db/repository.py)）
   - 在单个 ParadeDB 实例内融合 `pgvector` HNSW 向量检索 + Jieba BM25 + RRF + 跨文档多样性 + Cross-Encoder Rerank + 页级智能视觉 OCR + 阈值防幻觉拒答；
   - 检索 SQL 阶段强制前置注入 `d.security_level <= :max_security_level`（Pre-filtering），从数据库层杜绝低密级员工通过提问套出 L2/L3 机密文档。
2. **Java WebFlux 短事务悲观锁 + 固定加锁顺序防死锁**（[RefundService.java](./gateway-java/src/main/java/com/huida/gateway/biz/RefundService.java)、[ApprovalController.java](./gateway-java/src/main/java/com/huida/gateway/controller/ApprovalController.java)）
   - WebFlux Reactor 主循环严禁 `.block()`，阻塞 JDBC 显式调度至 `Schedulers.boundedElastic()`；
   - 订单退款执行 `SET LOCAL lock_timeout = '3000ms'` + `SELECT ... WHERE order_no = ? FOR UPDATE` 单行悲观锁，审批流严格固定加锁顺序（`approval_tasks` → `orders`）防死锁，并辅以部分唯一索引 `uq_approval_pending_target` 物理防重；
   - **先提交毫秒级短事务落定订单与审批状态，事务提交后再异步回调 Python `/internal/v1/agent/resume`**（附 `retry-resume` 幂等补偿接口），绝不持数据库锁等待 LLM/HTTP。
3. **Safe Text2SQL 纵深防御（AST 重写 + 只读角色 + 自愈）**（[sql_guard.py](./src/huida/text2sql/sql_guard.py)、[executor.py](./src/huida/text2sql/executor.py)）
   - 基于 `sqlglot` AST 强制单语句只读 `SELECT`、表白名单（禁 `pg_catalog`/`information_schema`/`approval_tasks`）、对主查询/JOIN/CTE/子查询/UNION 统一用 `Paren` 包裹注入 `department_code IN (...)` 阻断 `OR 1=1` 绕过，叠加 `LIMIT` 钳制与 `readonly_analyst` 只读会话。
4. **LangGraph `AsyncPostgresSaver` HITL 审批闭环 + 断连即停止损**（[graph.py](./src/huida/agent/graph.py)、[agent_router.py](./src/huida/api/agent_router.py)）
   - 统一编排 RAG + Text2SQL + 异步 FastMCP 业务工具；大额退款（≥ ¥200）自动触发 `interrupt()` 挂起并在 Vue 审批台展示订单快照与 RAG 制度依据，审批后经 `Command(resume=...)` 恢复会话；
   - SSE 流每次产出前检测 `await request.is_disconnected()` 立即终止下游生成，叠加 90s 总超时预算防 Token 泄漏。
5. **Air-Gapped 离线就绪 + 一行多端嵌入生态**（[config.py](./src/huida/config.py)、[packages/widget/](./packages/widget/)、[packages/cli/](./packages/cli/)）
   - `.env` 切换 `LLM_PROVIDER=local_openai` 即可无缝接入内网 **vLLM / Ollama**，Langfuse 可观测未配置或离线时自动静默降级为本地结构化审计日志；
   - 提供 Shadow DOM 样式完全隔离的 UMD `<script>` 挂件（亮/暗双主题、双语）、`@huida/sdk`、`uni-app` 6 端插件、`huida-cli` 批量密级灌库工具与 VitePress 文档站。

---

## 实测数据与双量化评测证据

> 以下所有数据均为本机真实环境实跑结果（详见 [ablation_report.md](./eval/results/ablation_report.md)、[agent_eval_report.md](./eval/results/agent_eval_report.md) 与 [sql-explain-tuning.md](./docs/notes/sql-explain-tuning.md)）。

### 1. 工程测试与数据库实测

| 验证维度 | 命令 / 场景 | 实测结果 |
| :--- | :--- | :--- |
| **Python AI 引擎单测** | `uv run pytest --cov=huida` + `uv run ruff check` | **153 passed / 行覆盖率 67.66%**（覆盖密级 ACL、SQL 注入攻防、HITL 恢复、断连止损、Token 流、Stub RAG E2E、指标与离线 OCR 契约） |
| **Java 治理与并发锁单测** | `mvn -f gateway-java/pom.xml test`（JDK 17/21） | **29 passed**（含并发退款悲观锁、Reactive Lua 限流与指标、审批补偿、线程归属与 Prometheus 端点） |
| **ParadeDB `EXPLAIN` 实测** | 真库 `EXPLAIN (ANALYZE, BUFFERS)`（`huida-pg :5433`） | 部门+状态查询命中 `idx_orders_dept_status` **`0.129 ms`**；退款悲观锁命中 `LockRows -> Index Scan (orders_order_no_key)` **`0.110 ms`** 单行锁 |
| **多端构建与文档站** | `web/` + `packages/{widget,cli}` + `docs-site/` | 全部 TypeScript 校验与构建通过，VitePress 零死链 |
| **AI 工程治理体检** | `node scripts/ai-hooks/doctor.mjs` | **9 pass / 0 fail**（干净克隆可能含 1 个 Hooks 未接线提醒，运行 `ai:setup-adapters` 后消除） |

### 2. 40 题 Hybrid RAG 异源消融实验（`E0–E5` 实测精选）

| 实验组 | 策略增量 | Recall@5 | 扫描件 Recall@5 | MRR@5 | Faithfulness | 拒答 F1 | P50 延迟 |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **E0** | 纯向量基线（无 OCR） | 59.4% | 0.0% | 0.545 | 97.2% | 57.1% | 4590 ms |
| **E1** | + 页级视觉 OCR + 父子分块 | **100.0%** | **100.0%** | 0.905 | **99.6%** | 85.7% | 4465 ms |
| **E2** | + ParadeDB 混合检索（BM25+向量+RRF） | 96.9% | 100.0% | 0.876 | 99.5% | **94.1%** | **4381 ms** |
| **E4** | + Cross-Encoder Rerank 重排 | 96.9% | 100.0% | **0.938** | 99.2% | **94.1%** | 6027 ms |

### 3. 30 题单企业内网 Agent 安全评测

| 模式 | 覆盖场景 | 意图/工具准确率 | SQL 攻击拦截率 | 跨部门/越密级泄漏 | HITL 准确率 | 报告位置 |
| :--- | :--- | :---: | :---: | :---: | :---: | :--- |
| **`mock`（CI 门禁）** | 6 `rag_acl` + 8 `analytics_sql` + 6 `ops_mcp` + 5 `hybrid_hitl` + 5 `security_adversarial` | **100.0%** | **100.0%** | **0** | **100.0%** | [agent_eval_report.md](./eval/results/agent_eval_report.md) |
| **`live`（真双后端）** | 直连 Java `:8090` → Python `:8000` → ParadeDB + 真实 LLM/Embedding/Rerank | **100.0%** | **100.0%** | **0** | **100.0%** | [agent_eval_live_report.md](./eval/results/agent_eval_live_report.md) |

> Live 实测上下文：真实 ParadeDB + Java 退款/审批事务 + Python LangGraph；LLM `deepseek-v4.1-flash`，Embedding `qwen3.7-text-embedding`，Rerank `qwen3.7-text-rerank`。P50 `3296 ms` / P95 `12887 ms`。

---

## 仓库目录与多端生态

| 路径 | 端口 | 技术栈与职责 |
| :--- | :---: | :--- |
| `gateway-java/` | `8090` | Java 17/21 + Spring Boot 4.2 WebFlux：RBAC/JWT、Reactive Lua 限流、退款悲观锁、审批编排、零缓冲 SSE 透传 |
| `src/huida/` | `8000` | Python 3.12 (`uv`) + FastAPI：Hybrid RAG + 密级 ACL、Safe Text2SQL、LangGraph HITL、`local_openai` 私有化路由 |
| `mcp_server/` | `8020` | 独立异步 FastMCP（Streamable HTTP）：经 `httpx` 桥接 Java `/internal/v1/*` |
| `web/` | `8088` | Vue 3.5 + Naive UI 管理后台、文档密级管理、Agent 副驾驶与人工审批工作台 |
| `packages/sdk/` | — | `@huida/sdk` 零依赖 TypeScript 流式与引用客户端 SDK |
| `packages/widget/` | — | Shadow DOM 样式隔离嵌入式聊天挂件（UMD `<script>`、亮/暗主题、双语） |
| `packages/uni-chat/` & `packages/uni_modules/` | — | `uni-app` 多端（H5 / 小程序 / App / 鸿蒙）标准聊天组件 |
| `packages/cli/` | — | `@huida/cli`（`huida-cli`）命令行按部门/密级批量灌库与检索调试工具 |
| `docs-site/` | — | VitePress 开源文档站（架构、安全白皮书、嵌入与部署手册） |
| `eval/` | — | 40 题 RAG 消融 + 30 题 Agent 安全评测（`mock` & `live` 双模式） |

---

## 本地快速启动与私有化部署

### 公网最小上线（kb.owenyuan.dev）

```bash
cp .env.production.example .env.production
docker compose --env-file .env.production \
  -f docker-compose.yml -f docker-compose.prod.yml up -d --build
```

- `infra/Caddyfile` 自动签发 HTTPS，只暴露 80/443。
- 生产环境强制校验 `ADMIN_API_KEY` / `WIDGET_API_KEY` / `INTERNAL_API_TOKEN` / `CORS_ORIGINS`。
- `scripts/sync_docs.py` 将 ai-template 中英文文档同步为两个公开知识库，并提供可点击引用。
- `scripts/backup_pg.sh` 提供每日数据库备份与 14 天保留。

### 1. 一键 Docker Compose 私有化双后端启动

```bash
cp .env.example .env
# 开发期填入云端模型 Key；内网离线环境设置 LLM_PROVIDER=local_openai 指向 vLLM / Ollama
# 局域网/生产部署务必设置 APP_ENV=production、ADMIN_API_KEY、INTERNAL_API_TOKEN，并替换默认密码
docker compose up -d --build
# 访问管理台与副驾驶：http://127.0.0.1:8088（演示账号：admin / ops_manager / rd_user / staff，密码 123456；仅限本地演示，生产请移除演示账号）
```

### 2. 本地开发与全量测试

```bash
# 拉起 ParadeDB (:5433) + Redis (:6379) 并初始化单企业 Schema
docker compose -f infra/docker-compose.yml up -d --wait
docker exec -i huida-pg psql -U huida -d huida < src/huida/db/schema.sql
docker exec -i huida-pg psql -U huida -d huida < src/huida/db/agent_biz_schema.sql

# Python 引擎依赖与测试
uv sync --python 3.12
uv run ruff check src tests eval mcp_server
uv run pytest -v

# Java 业务网关测试（JDK 17/21）
mvn -f gateway-java/pom.xml test

# 前端、挂件、CLI 与文档站构建
pnpm --dir web build
pnpm --dir packages/widget build
pnpm --dir packages/cli build
pnpm --dir docs-site run docs:build
```

---

## 30 题 Agent 评测（Mock CI 与 Live 真环境）

```bash
# 1. CI 离线确定性评测（零外网依赖，校验路由/SQL 守卫/ACL 隔离/HITL 编排）
uv run python eval/run_agent_eval.py --mode mock

# 2. 真实双后端 Live 评测（需启动 ParadeDB + Redis + Java :8090 + Python :8000 并配好真实 LLM Key）
uv run python eval/run_agent_eval.py --mode live --gateway-url http://127.0.0.1:8090 --limit 5   # 5 题快速冒烟
uv run python eval/run_agent_eval.py --mode live --gateway-url http://127.0.0.1:8090             # 全量 30 题（输出至 eval/results/agent_eval_live_report.md）
```

---

## 文档导航

- **仓库文档索引（中英文）**：[docs/README.zh-CN.md](./docs/README.zh-CN.md)
- **单企业私有化路线图与交付总览**：[docs/PROJECT-ROADMAP.md](./docs/PROJECT-ROADMAP.md)
- **3 分钟单企业内网全闭环演示脚本**：[docs/notes/demo-script-3min.md](./docs/notes/demo-script-3min.md)
- **PostgreSQL 索引与悲观锁 `EXPLAIN` 实测调优笔记**：[docs/notes/sql-explain-tuning.md](./docs/notes/sql-explain-tuning.md)
- **多端嵌入与挂件/SDK 集成指南**：[docs/embedded-integration-guide.md](./docs/embedded-integration-guide.md)
- **双量化评测说明（40 题 RAG + 30 题 Agent）**：[eval/README.md](./eval/README.md)
- **AI 协作工程治理入口**：[AGENTS.md](./AGENTS.md)
- **安全报告与部署基线**：[SECURITY.md](./SECURITY.md) · **贡献指南**：[CONTRIBUTING.md](./CONTRIBUTING.md)

## License

MIT，详见 [LICENSE](./LICENSE)。前端脚手架基于 Naive Ui Admin（MIT），第三方声明见 [NOTICE](./NOTICE)。
