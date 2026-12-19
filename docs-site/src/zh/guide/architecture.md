# 双后端架构与安全白皮书

## 1. 为什么选择「单企业私有化 + Java/Python 双后端」

参考 Onyx、RAGFlow、MaxKB 等开源企业知识库工程实践，真实企业内部知识库的核心诉求是 **数据不出内网、权限零越界、业务强一致、部署轻量化**：

1. **Java 业务治理核心（`gateway-java/`，Spring Boot 4.2 WebFlux `:8090`）**：
   - 统一外部入口 BFF：JWT 鉴权、部门 RBAC 与最高密级派生（`allowed_departments`、`max_security_level`）；
   - Reactive Redis 原子 Lua 令牌桶限流（无 `.block()`，Redis 故障自动优雅降级）；
   - 核心业务表（`departments` / `products` / `orders` / `approval_tasks`）**唯一写主**，退款使用 `@Transactional(rollbackFor = Exception.class)` + `SELECT ... FOR UPDATE` 悲观锁 + `BigDecimal` + 部分唯一索引防重退；
   - 人工审批工作台：先在 `boundedElastic` 短事务内落定订单与审批单，事务提交后再非阻塞回调 Python 恢复 LangGraph 会话。
2. **Python 纯 AI 引擎（`src/huida/`，FastAPI + Python 3.12 `:8000`）**：
   - Hybrid RAG（OCR / 父子分块 / pgvector + ParadeDB BM25 + RRF + Cross-Encoder Rerank），检索 SQL 强制下推 `department_code` 与 `security_level <= :max_security_level` 前置硬过滤；
   - Safe Text2SQL：`sqlglot` AST 只读白名单 + 强制 `Paren` 包裹注入 `department_code IN (...)`（防 `OR 1=1` 与 CTE 遮蔽）+ `readonly_analyst` 只读连接池 + 5s 超时；
   - LangGraph 多智能体编排与 `AsyncPostgresSaver` HITL `interrupt()` / `Command(resume)` + 客户端断连即停止损；
   - OpenAI 兼容模型层：支持一键切换内网 `vLLM / Ollama`（`local_openai`）。
3. **独立 MCP 业务桥接（`mcp_server/server.py` `:8020`）**：
   - 纯异步 `httpx.AsyncClient` 桥接 Java `/internal/v1/*` 内部签名 API，零直连数据库；
   - 部门权限与发起人收口至服务端 `ContextVar`，绝不暴露给 LLM 自由伪造。

## 2. 组织角色与三级文档密级矩阵

| 角色 | 可访问部门 | 最高文档密级 | 审批权限 |
| :--- | :--- | :---: | :--- |
| `ROLE_ADMIN` | `["*"]`（全公司） | L3 机密 | 全部部门审批单 |
| `ROLE_OPS_MANAGER` | `["public", "ops_dept"]` | L2 内部 | 运营部审批单 |
| `ROLE_FINANCE` | `["public", "finance_dept", "ops_dept"]` | L3 机密 | 财务/运营审批单 |
| `ROLE_RD` | `["public", "rd_dept"]` | L2 内部 | 无 |
| `ROLE_STAFF` | `["public"]` | L1 公开 | 无 |

## 3. 跨服务安全边界（Fail-Closed）

- Java → Python / MCP 内部调用统一携带 `X-Internal-Token` 恒定时间比对签名与 `X-Request-ID`；
- 生产环境开启 `INTERNAL_API_TOKEN` 后，Python `/api/v1/agent/stream` 与 `/internal/v1/agent/resume` 拒绝未验签直连（401）；
- Agent 会话线程在 Java 网关强制冠以 `u:{username}:` 命名空间，Python 端二次校验 `user_id` 归属防会话劫持。
