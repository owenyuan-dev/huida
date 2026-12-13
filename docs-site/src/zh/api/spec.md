# 跨服务 API 契约规范

## 1. Java 业务治理网关（对外统一入口 `:8090` / Nginx `/gateway-api/`）

| 方法 | 路径 | 鉴权 | 说明 |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/gateway/health` | 公开 | 网关与下游 AI 引擎健康探针 |
| `POST` | `/api/gateway/auth/login` | 公开 | 登录换取 JWT 及部门/密级/审批权限画像 |
| `GET` | `/api/gateway/auth/me` | Bearer JWT | 获取当前登录员工权限主体 |
| `POST` | `/api/gateway/agent/stream` | Bearer JWT | 限流 + `kb_ids` 部门裁剪 + `u:{user}:` 线程隔离 + SSE 零缓冲透传 |
| `GET` | `/api/gateway/approvals` | 主管/管理员 JWT | 查询本部门或全局人工审批工单（`limit <= 100`） |
| `POST` | `/api/gateway/approvals/{id}/resolve` | 主管/管理员 JWT | 先短事务 `FOR UPDATE` 落定订单与审批单，再回调 Python 恢复会话 |
| `POST` | `/api/gateway/approvals/{id}/retry-resume` | 主管/管理员 JWT | 幂等补偿重放已审批单据的 LangGraph 恢复回调 |

## 2. 内部签名边界（仅服务间通信，强制 `X-Internal-Token`）

| 方向 | 方法 | 路径 | 职责 |
| :--- | :--- | :--- | :--- |
| Python / MCP → Java | `GET` | `/internal/v1/orders/{orderNo}` | 按 `X-Allowed-Departments` 校验部门归属查订单 |
| Python / MCP → Java | `GET` | `/internal/v1/products/inventory` | 按部门范围查询备件/商品库存 |
| Python / MCP → Java | `POST` | `/internal/v1/refunds/draft` | 悲观锁退款草稿（`<200` 直退，`>=200` 建待审批单） |
| Java → Python | `POST` | `/internal/v1/agent/resume` | 携带 `thread_id` + `approval_id` 恢复 LangGraph `Command(resume)` |

## 3. Python 纯 AI 引擎（`:8000` / Nginx `/rag-api/`）

| 方法 | 路径 | 说明 |
| :--- | :--- | :--- |
| `GET` | `/api/v1/health` | 模型 Provider、BM25 后端与 Checkpointer 状态 |
| `GET / POST` | `/api/v1/kbs` | 企业知识库查询与新建（绑定 `department_code`） |
| `POST` | `/api/v1/documents/upload` | 上传文档（支持 `security_level=1|2|3`、`parse_engine`、`chunk_strategy`） |
| `POST` | `/api/v1/debug/retrieve` | Hybrid RAG 检索调试与分阶段分数对比 |
| `POST` | `/api/v1/chat/stream` | 溯源问答 SSE 流式接口（含客户端断连止损） |
| `POST` | `/api/v1/agent/stream` | LangGraph 多智能体 SSE 流式接口（Fail-Closed 验签） |
