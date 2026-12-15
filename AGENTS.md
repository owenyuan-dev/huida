# AGENTS.md — AI Engineering Harness (Single Entry Point)

> **单一事实源**：本文件 + `.agents/` 是项目唯一 AI 工程规范入口（遵循 AAIF `AGENTS.md` + `agentskills.io` 一级 Skill 规范）。按任务按需加载对应 Skill，避免一次性全量读取造成上下文稀释。

## 1. 工作流命令路由（9 个正交 `dev-*` Skills）

| 任务场景 | Skill 入口 | 定位与职责 |
| :--- | :--- | :--- |
| **产品调研 / 盘问 / 需求拆解** | `.agents/skills/dev-discover/SKILL.md` | `product` / `grill` / `breakdown` |
| **新功能 / 页面 / 接口 / 全栈开发** | `.agents/skills/dev-development/SKILL.md` | 契约先行垂直切片 + 实跑验证 + 自审 |
| **Bug 定位与最小修复** | `.agents/skills/dev-bugfix/SKILL.md` | 先复现 → 根因 → 最小修复 → 回归单测 |
| **行为不变重构 / 性能优化** | `.agents/skills/dev-refactor/SKILL.md` | 锁基线 → 小步演进 → 前后数据对比 |
| **代码自审 / PR 独立审查** | `.agents/skills/dev-review/SKILL.md` | `self` / `pr` 六维审计（`[CRITICAL]` 清零） |
| **影响面分析 / 浏览器联调验收** | `.agents/skills/dev-test/SKILL.md` | `impact` / `verify`（Console/Network/双视口） |
| **研发四阶段门禁** | `.agents/skills/dev-gate/SKILL.md` | `dor` / `dod` / `release` / `retro` |
| **发版与上线检查** | `.agents/skills/dev-release/SKILL.md` | 门禁 → 构建冒烟 → 合并打标 → 回滚预案 |
| **任务系统操作** | `.agents/skills/dev-task/SKILL.md` | Provider 契约入口（默认人工清单，插件可扩展） |
| **多 Agent 编排 / 并行派发** | `.agents/skills/dev-orchestrate/SKILL.md` | 主控 + Worker 角色分工、任务 DAG、交叉评审与证据验收 |

## 2. 通用领域能力 Skills（按任务按需读取）

- **工程判断与契约**：`.agents/skills/engineering-craft/SKILL.md`
- **安全、容错与性能**：`.agents/skills/stability-security/SKILL.md`
- **分层测试与验证**：`.agents/skills/testing-qa/SKILL.md`
- **视觉品味与微交互**：`.agents/skills/design-craft/SKILL.md`
- **Git 提交与发布**：`.agents/skills/git-delivery/SKILL.md`
- **复利记忆与子代理治理**：`.agents/skills/memory-governance/SKILL.md`

## 3. 已安装技术栈专项 Skills（由 `init-template` 按实装 Flavor 动态维护）

<!-- STACK_SKILLS_START -->
- **vue-admin / `naive-ui-admin-skill`**：`.agents/skills/naive-ui-admin-skill/SKILL.md` — Use when building, refactoring, or reviewing Vue 3 + Naive UI ad…
- **vue-admin / `vue3-typescript-skill`**：`.agents/skills/vue3-typescript-skill/SKILL.md` — Use when building, refactoring, or reviewing Vue 3.4/3.5+ TypeSc…
- **backend-python / `python-fastapi-skill`**：`.agents/skills/python-fastapi-skill/SKILL.md` — Use when building, refactoring, or reviewing Python 3.11/3.12+ F…
- **backend-java / `java-springboot-skill`**：`.agents/skills/java-springboot-skill/SKILL.md` — Use when writing, refactoring, or reviewing Java 17/21 and Sprin…
- **database / `redis-cache-queue-skill`**：`.agents/skills/redis-cache-queue-skill/SKILL.md` — Use when implementing Redis caching, atomic Lua rate limiters, d…
- **database / `relational-sql-migration-skill`**：`.agents/skills/relational-sql-migration-skill/SKILL.md` — Use when designing PostgreSQL or MySQL schemas, writing Drizzle/…
- **fullstack / `contract-sync-skill`**：`.agents/skills/contract-sync-skill/SKILL.md` — 后端契约资产同步与消费：接口联调找端点/核对字段/查枚举与状态字典/确认契约变更/同步前端 TS 契约副本时使用
- **fullstack / `fullstack-auth-security-skill`**：`.agents/skills/fullstack-auth-security-skill/SKILL.md` — Use when implementing authentication (JWT access/refresh rotatio…
- **fullstack / `fullstack-contract-delivery-skill`**：`.agents/skills/fullstack-contract-delivery-skill/SKILL.md` — Use when building end-to-end fullstack features spanning databas…
- **fullstack / `fullstack-streaming-ai-skill`**：`.agents/skills/fullstack-streaming-ai-skill/SKILL.md` — Use when building fullstack AI chat, Generative UI cards, Server…
- **fullstack / `fullstack-testing-skill`**：`.agents/skills/fullstack-testing-skill/SKILL.md` — TypeScript 全栈 Monorepo（Fastify 5 + Drizzle + Next.js 16 + Vite A…
- **enhancement:ai-safety / `ai-safety-governance`**：`.agents/skills/ai-safety-governance/SKILL.md` — AI 应用安全、Prompt 注入防护、结构化输出校验与 Token 成本预算治理规范（仅启用 ai-safety 增强的项目生…
<!-- STACK_SKILLS_END -->

## 4. 全局执行铁律

1. **先读后写**：先查 `.agents/project/overview.md`、`.agents/project/conventions.md` 与 `.agents/memory/MEMORY.md`；跨模块 / 高风险 / >3 文件任务先在 `.agents/changes/<slug>/` 落盘 `proposal.md` + `tasks.md`。
2. **高风险链路强制复核**：涉及认证、权限、支付、配额、多租户隔离、数据库迁移或全局配置时，必读 `stability-security` 并在交付中标明 **High Risk**。
3. **确定性红线禁越**：严禁明文密钥入库、严禁手改生成物、严禁未带 `-- allow-destructive` 豁免的破坏性 DDL（由 `post-edit-check` 硬阻断）。
4. **反自评偏差与真实验证**：复杂/高危改动委派 `diff-reviewer` 独立审查；未实际运行的测试命令严禁宣称通过。
5. **标准交付五项**：每次收尾输出 `Summary` / `Changed Files` / `Risks & Compatibility` / `Tests & Validation` / `Human Review Focus`，非平凡踩坑写入 `.agents/memory/MEMORY.md`。

## 5. 治理与门禁命令

<!-- GOV_COMMANDS_START -->
```bash
node scripts/ai-hooks/setup-adapters.mjs   # 按 stack-profile.json 的 tools 按需派生工具入口（加 --sync-memory 镜像记忆）
node scripts/ai-hooks/doctor.mjs           # 一键体检（Node / AGENTS.md / Hooks / Adapter / 规则防漂移 / 契约）
node scripts/ai-hooks/sync-adapters.mjs    # 校验 Adapter 一致性
node scripts/check-ai-rules.mjs            # 校验规则防漂移
node scripts/ai-roi-report.mjs             # 生成团队级 AI 效能 ROI 报告
```
<!-- GOV_COMMANDS_END -->
