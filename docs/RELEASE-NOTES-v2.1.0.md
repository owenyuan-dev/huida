# Huida v2.1.0 Release Notes

> 发布日期：2026-12-19
> 类型：季度加固 + 真实链路收口（非破坏性架构调整，生产配置有新增门禁）

## 1. 核心交付

1. **P0 安全清零**
   - Agent KB 元数据拉取注入 `X-Admin-Key`，401/403 显式告警，空授权交集 Fail-Closed。
   - MCP 跨容器可配置监听 + `X-Internal-Token` 中间件 + 调用上下文隔离。
   - 生产强制禁用演示账号；默认 JWT/内部/Admin 密钥启动失败。
   - Nginx/Caddy 边缘阻断 `/internal/*`、`/actuator/*`、`/metrics`。
2. **真实 LLM 与 Token 流**
   - `AsyncOpenAI` 逐 Token 流式 + LangGraph custom writer；断连逐 Token 止损。
   - 规则未命中才走轻量 LLM 路由；`resolved_query` 支持多轮指代；历史摘要 1200 字符上限。
3. **证据链**
   - 确定性 Stub LLM/Embedding/Rerank + 真实上传/解析/分块/向量化/检索 E2E。
   - 30 题 Live 双后端评测 **30/30**（真实 DeepSeek LLM）。
   - SQL Guard 部署态探针；Mock/Live 夹具统一。
4. **HITL 跨角色闭环**
   - Java/Python 线程状态查询 + 发起人 3 秒轮询；批准/驳回终态自动回显。
   - 夜间全栈 HITL 工作流与 14 天产物保留。
5. **生产可靠性**
   - Redis 配额全异步；文档解析重启自愈 + 一键重试。
   - 两端 Prometheus 指标与最小抓取/阈值文档。
   - OpenAPI 类型消费、模板元数据/死依赖清理、挂件推荐问题配置化。
   - Spring Boot 升级 4.2.0；保留 jjwt 的 Jackson 2 BOM 覆盖；Web 升级 vue-i18n/lodash。
   - 离线 OCR `PageOCREngine` 扩展点与 Docling Sidecar 结论。
   - 检索连接池/召回线程池调优：100 VU 下 SSE P95 12450ms→1832ms，检索 P95 10013ms→951ms。

## 2. 验证结果

| 门禁 | 结果 |
| :--- | :--- |
| Ruff | ✅ clean |
| Pytest | ✅ 153 passed / 67.66% |
| Maven | ✅ 29 passed（JDK 17/21） |
| Web type-check + build | ✅ 通过 |
| Stub RAG E2E | ✅ 4 文档真实入库 + 检索 + ACL |
| Live 30 题 | ✅ 30/30，意图/工具/HITL/SQL 拦截 100%，越权 0 |
| 浏览器 E2E | ✅ 11/11 |
| 跨角色 HITL | ✅ 批准 + 驳回终态均可轮询 |
| `/metrics` + `/actuator/prometheus` | ✅ 200 |
| Trivy fs（HIGH/CRITICAL） | ✅ 0（Java/Python/Web 锁文件） |

## 3. 升级注意事项（Breaking / Operational）

- 生产环境必须设置：
  - `GATEWAY_JWT_SECRET` ≥ 32 字符且非默认；
  - `INTERNAL_API_TOKEN` ≥ 16 字符；
  - `ADMIN_API_KEY` ≥ 16 字符；
  - `APP_ENV=production` 时内置演示账号强制禁用。
- `stub` Provider 禁止在 `APP_ENV=production` 启用；仅用于 CI/离线验证。
- 新增可选配置：`WIDGET_SUGGESTED_QUESTIONS`、`OCR_ENGINE=cloud|docling`。
- 公网边缘不再透出 `/internal/*`、`/actuator/*`、`/metrics`。

## 4. 已知边界

- 本次 Live 报告使用真实 `deepseek-v4.1-flash` + `qwen3.7-text-embedding` + `qwen3.7-text-rerank`，30/30 通过，P50 3296ms / P95 12887ms。
- HU-33 夜间工作流已落仓，连续多日绿灯需由 CI 日程累积。
- Docling 未打入主镜像，离线客户按 Sidecar 接入。

## 5. 回滚

1. 代码/镜像：回退到上一稳定 tag（`v2.0.x`）并 `docker compose up -d --build`。
2. 配置：恢复上一版 `.env`；移除新增生产门禁变量时需同步确认 `APP_ENV` 不是 `production`。
3. 数据库：使用发布前快照 `pg_restore` 恢复；本次发布无表结构变更，风险低。
4. 验证：`/api/v1/health`、`/api/gateway/health`、登录、知识库检索、审批恢复。
5. 详细演练记录：[rollback-drill-v2.1.0.md](./runbooks/rollback-drill-v2.1.0.md)

## 6. 关联材料

- [v2.1 开发计划](./DEVELOPMENT-PLAN.md)
- [Live 评测报告](../eval/results/agent_eval_live_report.md)
- [公网上线 Runbook](./public-launch-runbook.zh-CN.md)
- [指标抓取与阈值](../deploy/README.zh-CN.md)
