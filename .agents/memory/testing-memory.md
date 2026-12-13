# 测试与回归避坑记忆（Testing Memory）

> 本文件仅记录**不含任何密钥或真实凭证**的长期测试经验、高危回归必测点与已知 Flaky 规避方法。
> 本地端口与开发态演示角色清单见 `.agents/project/testing-env.md`；真实密钥仅存根目录 `.env`（已 `.gitignore`）。

---

## 高危回归必测基线（Huida 单企业私有化架构）

- **单企业部门与密级越权（ACL / IDOR）**：
  - 必用 `staff`（`L1`/`public`）、`ops_manager`（`L2`/`ops_dept`）、`admin`（`L3`/`*`）三档账号交叉测试知识库检索、文档上传/查询、审批决策与 Agent `thread_id` 续跑，断言低权限角色无法越级召回 `L2/L3` 文档、无法跨用户劫持 `thread_id`、无审批角色调用审批返回 `403`。
- **Text2SQL 真实执行防绕过**：
  - `src/huida/text2sql/sql_guard.py` 单测不能只校验字符串输出，必须用内存 SQLite 真实建表并执行 `OR 1=1`、括号 JOIN、CTE 遮蔽等攻击 SQL，断言返回行数严格受限且零越权数据泄露。
- **Pydantic `BaseSettings` 本地 `.env` 隔离**：
  - 凡是在 `tests/` 中构造 `Settings(...)` 验证默认配置或分支逻辑，必须显式传入 `_env_file=None`（如 `Settings(_env_file=None, ...)`），防止本地存在真实 `.env` 时覆盖默认值导致单测误失败。
- **SSE 分片、`\r\n` 与断连取消**：
  - 覆盖单个 SSE 事件帧被拆成多段 TCP chunk、反代/WebFlux 归一化为 `\r\n\r\n`、以及流尾 `TextDecoder.decode()` 多字节 UTF-8 flush；测试用户取消后上游流及时中止。
- **退款审批短事务与重试幂等**：
  - `gateway-java/` 必须验证并发审批下 `SELECT ... FOR UPDATE` 防重复通过、数据库提交后才触发 Python `/resume`、以及 `/retry-resume` 幂等补偿。
- **MCP 鉴权防提权**：
  - 必须断言 `mcp_server/server.py` 的 Tool Schema 中不含 `allowed_departments` / `requester` 等权限参数，仅通过服务端 `ContextVar` 注入。

## 浏览器与 E2E 避坑沉淀

- **严禁硬编码 `waitForTimeout` 盲等**：一律等待明确的 DOM 语义定位器（`getByRole` / `getByText`）或接口响应完成。
- **双视口与零报错门禁**：验收必须同时核验 `1440x900`（桌面）与 `390x844`（窄屏）零横向溢出、Console 0 Error、核心接口 HTTP 200（无 401/403/500 静默吞错）。
- **无外网依赖与精准提交**：离线 CI 绝不依赖公有云 Langfuse 或真实云端 LLM；工作区存在未提交底座文件时，务必使用 `git commit --only <paths>` 并在提交前检查 `git diff --cached --stat`。
