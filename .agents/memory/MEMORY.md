# Memory 索引

> 按主题聚类分组（组内最近变更优先）。已完成的历史状态标注 `[已完成 YYYY-MM-DD]`。新条目加在对应组顶部，按需跑 `node scripts/ai-hooks/setup-adapters.mjs --sync-memory` 镜像到 Claude 私有路径。机制见 `README.md`，写入规范见 `.agents/skills/memory-governance/SKILL.md`。

## AI 治理与流程

- [测试与回归避坑记忆](testing-memory.md) — 单企业 L1/L2/L3 ACL 交叉验证、SQL Guard 内存 SQLite 实跑、`Settings(_env_file=None)` 防 `.env` 污染、SSE `\r\n` 分片与双视口验收基线

## 业务 / 技术域

- [Phase 4 实连 E2E 与本地联调踩坑](phase4-e2e-and-local-dev.md) — `Settings(_env_file=None)` 测试隔离、Agent 拒答优先于澄清、宿主机 `:8090` 端口冲突降级 `:8091`、`web/` Corepack 挂起绕过与 ParadeDB 实测 EXPLAIN 索引策略
- [Phase 2 & 3 安全、契约与前端挂件踩坑](phase2-3-security-and-widget-pitfalls.md) — MCP ContextVar 防提权、Java/Vue Auth & ECharts 契约对齐、Shadow DOM `?inline` CSS + DOMPurify + `reactive()` 流式更新、pnpm v11 `allowBuilds` 与内网 Langfuse 默认值
- [Phase 1 工具链与 sqlglot 30.40 踩坑](phase1-toolchain-and-sqlglot.md) — `uv --python-preference only-managed`、JDK 17/21 兼容、`sqlglot 30.40` `CurrentVersion` / 括号 JOIN `Table.args["joins"]` / CTE 遮蔽防绕过要点
