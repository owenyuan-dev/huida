---
name: python-fastapi-skill
description: Use when building, refactoring, or reviewing Python 3.11/3.12+ FastAPI services, async database access, LangGraph/MCP AI workflows, or pytest suites. Prevents asyncio event-loop starvation, connection leaks, and LLM/SQL security vulnerabilities.
metadata:
  applicable_flavors: "backend-python,fullstack"
---

# Python 3.12+ & FastAPI 生产工程规范

## 1. `asyncio` 并发与防事件循环卡死铁律（面试与生产头号杀手）

1. **`async def` 内零同步阻塞 I/O**：
   - ❌ 严禁在 `async def` 中直接调用 `requests.get()`、`time.sleep()`、每次请求新建同步 `psycopg.connect()` 或同步 `fitz/pymupdf` 解析大文档——这会**冻结整个 Uvicorn Worker 的单线程事件循环**，导致所有并发请求假死！
   - ✅ 纯 I/O 优先使用原生异步客户端：单例复用的 `httpx.AsyncClient`（在 FastAPI `lifespan` 中管理生命周期）、`psycopg_pool.AsyncConnectionPool` / `SQLAlchemy AsyncSession`、`redis.asyncio`。
   - ✅ 无法异步化的第三方同步 SDK 或轻 CPU 任务，必须显式委托 `await starlette.concurrency.run_in_threadpool(fn, ...)`；重 CPU 解析（OCR/大文件切片）抽离至独立进程/队列 Worker（ARQ / Celery）。
2. **外部并发限流保护**：批量调用 Embedding / Rerank / LLM 接口时必须用 `asyncio.Semaphore(N)` 控制并发上限，严禁无界 `asyncio.gather(*hundreds_of_tasks)` 瞬间打爆下游 429 或连接池。

## 2. 现代工具链、类型与 Pydantic v2 契约

- **包管理与静态门禁**：统一使用 `uv`（锁死 `uv.lock`）+ `ruff check` & `ruff format`；全量函数入参与返回值必须标注现代类型注解（`list[str]`、`dict[str, Any]`、`X | None`，启用 `from __future__ import annotations`）。
- **Pydantic v2 标准写法**：
  - 使用 `model_config = ConfigDict(from_attributes=True, extra="forbid")`、`model_validate`、`model_dump`、`@field_validator`（严禁混用已废弃的 Pydantic v1 `class Config`、`.dict()`、`@validator`）。
  - 严格分离 `CreateReq`、`UpdateReq`、`RespVO` 与 ORM Entity，严禁把含密码哈希、内部权限键的数据库对象直接序列化返回。
- **配置管理与测试隔离**：统一继承 `pydantic_settings.BaseSettings` 启动期强校验必填环境变量，禁止业务代码各处裸写无兜底的 `os.environ["..."]`；**单元测试实例化 `Settings(...)` 必须显式传 `_env_file=None`**，防止开发者本地 `.env` 静默覆盖默认值污染离线单测。

## 3. AI 引擎专项安全与止损红线（RAG / Text2SQL / LangGraph / MCP）

1. **流式断连即停止损**：SSE `StreamingResponse` 生成循环中必须检查 `if await request.is_disconnected(): break` 并主动关闭上游 LLM Stream，防止前端取消后后端继续白烧 Token。
2. **防 Agent 死循环预算**：LangGraph 状态图必须同时配置 `recursion_limit`、`step_count` 硬上限与单节点 `asyncio.wait_for` 超时预算；高危写操作（退款/删改生产数据）必须通过 `interrupt()` 接入人工审批或幂等校验。
3. **Text2SQL 纵深防御（`sqlglot` AST 防绕过）**：LLM 生成的 SQL 必须经过 `sqlglot` AST 只读与表名白名单校验 + 强制注入权限过滤条件与 `LIMIT` 上限 + **使用数据库层仅具 `SELECT` 权限的只读角色连接执行**；权限注入时须用 `exp.Paren` 包裹既有 `WHERE` 防 `OR 1=1` 优先级逃逸，同时递归覆盖括号 JOIN（`Table.args["joins"]`）并禁止 CTE 别名遮蔽业务表（详见 `references/ai-rag-mcp-eval.md`）。
4. **安全比对**：Webhook / API Key 鉴权比对一律使用 `hmac.compare_digest`，防时序攻击。

## 4. 测试与评测门禁（Pytest + Eval）
- 使用 `pytest` + `pytest-asyncio` + `httpx.AsyncClient(transport=ASGITransport(app=app))` 编写接口测试；外部付费 LLM / OSS 调用在单测中通过依赖注入协议（`Protocol`）替换为确定性 Fake，确保 CI 毫秒级离线可跑。
- 涉及检索策略、切块、Prompt 或 Agent 路由改动时，必须同步回归评测集（详见 `references/ai-rag-mcp-eval.md`）。

## 参考

- `references/ai-rag-mcp-eval.md` — Hybrid RAG 租户隔离、FastMCP Server 规范、LangGraph HITL 与评测驱动开发。
