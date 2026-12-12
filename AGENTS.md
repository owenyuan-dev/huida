# AGENTS.md — AI Engineering Router (Single Entry Point)

> **权威源声明**：根 `AGENTS.md` + `.agents/` 是本项目唯一的 AI 协作与工程规范权威源（不再维护平行的 `CLAUDE.md` 第二套正文）。开始任何任务前，先按下表识别任务类型并按需加载对应 Workflow 与所选技术栈 Flavor 的专项 Skills（遵循渐进式披露，按改动对象按需读取）。

## 1. 主开发工作流路由（Workflow Router）

| 任务类型 | 命令入口 | 内部 Workflow | 通用必读 Core Skills |
| :--- | :--- | :--- | :--- |
| **新功能 / PRD / 页面 / 接口开发** | `dev-development` | `.agents/workflows/development.md` | `workflow-orchestration-skill`、`api-skill`（+ 所选栈 Flavor 技能） |
| **Bug 定位与修复** | `dev-bugfix` | `.agents/workflows/bugfix.md` | `review-skill`、`testing-skill`（+ 故障域对应技能） |
| **架构重构 / 性能优化** | `dev-refactor` | `.agents/workflows/refactor.md` | `workflow-orchestration-skill`、`review-skill`、`testing-skill` |
| **PR / 合并代码审查** | `dev-pr-review` | `.agents/workflows/pr-review.md` | `review-skill`、`testing-skill` |
| **发版与上线检查** | `dev-release` | `.agents/workflows/release.md` | `release-skill`、`testing-skill`、`git-mr-skill`、`env-debug-skill`、`pre-release-review-skill`、`git-release-merge-skill` |

## 2. 质量门禁与交付生命周期命令（Gate & Ops Skills）

| 场景 | 命令入口 | 路由真源 |
| :--- | :--- | :--- |
| **代码自审（写完代码强制执行）** | `dev-code-review` | `.agents/skills/core/code-review-skill.md` |
| **极简主义编码约束（防过度设计）** | `dev-ponytail` | `.agents/skills/dev-ponytail/SKILL.md` |
| **开发前技术评审（DoR Gate）** | `dev-pre-development-review` | `.agents/skills/core/pre-development-review-skill.md` |
| **提测前准入检查（DoD Gate）** | `dev-pre-test-check` | `.agents/skills/core/pre-test-check-skill.md` |
| **提测影响面与回归重点清单** | `dev-test-impact` | `.agents/skills/core/test-impact-skill.md` |
| **上线前门禁审查（Go / Hold / No-Go）** | `dev-pre-release-review` | `.agents/skills/core/pre-release-review-skill.md` |
| **迭代无指责复盘（Postmortem）** | `dev-post-development-retrospective` | `.agents/skills/core/post-development-retrospective-skill.md` |
| **全周期交付编排 / 需求拆解** | `dev-delivery-lifecycle` / `dev-requirement-breakdown` | `.agents/skills/dev-delivery-lifecycle/SKILL.md` |

## 3. 按技术栈 Flavor 动态挂载的专项规范（见 `.agents/stack-profile.json`）

- **React / Next.js (`react-nextjs`)**：`react-typescript-skill`、`nextjs-app-router-skill`、`react-state-query-skill`
- **Vue3 / 中后台 / 多端 (`vue-base` / `admin-naive` / `uni-app`)**：`vue3-typescript-skill`、`pinia-skill`、`composables-skill`（+ 对应端 UI/路由技能）
- **后端服务 (`backend-node` / `backend-python` / `backend-java`)**：`nodejs-fastify-nestjs-skill` / `python-fastapi-skill` / `java-springboot-skill`
- **数据与缓存队列 (`database`)**：`relational-sql-migration-skill`、`redis-cache-queue-skill`
- **全栈协同 (`fullstack`)**：`fullstack-contract-delivery-skill`、`fullstack-auth-security-skill`、`fullstack-streaming-ai-skill`

## 4. 全局执行铁律

1. **先读后写**：识别任务类型 → 读 `.agents/project/` 项目事实源与相关 Skill → 列拟改文件（跨模块 / 高风险 / >3 文件任务落 `.agents/plans/active/`）→ 再编码。
2. **高风险链路强制复核**：涉及认证/Token、支付/退款/配额、多租户隔离、数据库迁移、全局网关/构建配置时，编码前必读 `core/security-skill.md`，交付时显式标记 **High Risk**。
3. **禁止手改生成物**：ORM Client、OpenAPI 生成类型、路由清单等自动生成文件见 `.agents/rules/generated-files-rules.md`，一律改源头并重跑生成命令。
4. **记忆复利沉淀**：非平凡踩坑根因与架构取舍写入 `.agents/memory/`（真源入 Git），禁止只留在本地临时会话。
5. **标准交付五项**：每次任务收尾输出 `Summary` / `Changed Files` / `Risks & Compatibility` / `Tests & Validation` / `Human Review Focus`。

## 5. 常用工程与 AI 治理命令

```bash
pnpm ai:setup-adapters    # 从 .agents/ 同步生成 Claude / CodeBuddy / Trae 技能与 Subagents 入口 + Memory 镜像
pnpm check:adapters       # 校验多工具 Adapter 与单一事实源一致性
pnpm check:rules          # 扫描 AGENTS.md / .agents 规则中失效路径、脚本名与过期校准日期
pnpm ai:metrics           # 汇总本月 AI Hooks 质量门禁度量报告
```
