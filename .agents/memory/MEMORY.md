# Memory 索引

> 按主题聚类分组（组内最近变更优先）。已完成的历史状态标注 `[已完成 YYYY-MM-DD]`。新条目加在对应组顶部，按需跑 `node scripts/ai-hooks/setup-adapters.mjs --sync-memory` 镜像到 Claude 私有路径。机制见 `README.md`，写入规范见 `.agents/skills/memory-governance/SKILL.md`。

<!-- 本文件是模板空索引。接入项目后，按下方分组沉淀 memory：
     每条格式「- [标题](<slug>.md) — 一句话 hook（踩坑根因 / 关键决策 / 架构状态）」。
     memory 只记「git log / CLAUDE.md / 代码本身看不出，且未来会再用到」的 why。详见 memory-skill.md §2。 -->

## AI 治理与流程

<!-- 示例（删掉本注释后使用）：
- [禁止主动 dev 调试](no-dev-debug-manually.md) — 用户要求不主动启动 dev server / 不跑真机验收，运行时验收全交人工；AI 只做静态验证
- [外部 skill 治理立场](external-skills-governance.md) — 外部 skill 不留原始形态，本地化到 core（抽方法论→单文件+补路由+删原目录）
-->

## 业务 / 技术域

- [Phase 2 & 3 安全、契约与前端挂件踩坑](phase2-3-security-and-widget-pitfalls.md) — MCP ContextVar 防提权、Java/Vue Auth & ECharts 契约对齐、Shadow DOM `?inline` CSS + DOMPurify + `reactive()` 流式更新、pnpm v11 `allowBuilds` 与内网 Langfuse 默认值
- [Phase 1 工具链与 sqlglot 30.40 踩坑](phase1-toolchain-and-sqlglot.md) — `uv --python-preference only-managed`、JDK 17/21 兼容、`sqlglot 30.40` `CurrentVersion` / 括号 JOIN `Table.args["joins"]` / CTE 遮蔽防绕过要点

<!-- 按项目实际技术栈分组。示例主题：认证 · 请求层 · 状态管理 · UI 组件 · 构建 · 平台能力 · 第三方库踩坑 -->
