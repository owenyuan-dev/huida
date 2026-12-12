# Agents 工作区

> `.agents/` 是团队 AI 协作资产的唯一维护目录。
> `AGENTS.md`（根）、`.codebuddy/`、`.cursor/`、`.codex/` 等工具入口只负责路由或适配到这里，不维护第二份规范正文。
> `.claude/skills/dev-*` 与 `.codebuddy/skills/dev-*` 是生成入口（`pnpm ai:setup-adapters` 从 `.agents/skills/dev-*` 生成），不入库、不手改。

## 目录职责

| 路径 | 职责 |
| --- | --- |
| `workflows/` | 任务工作流：开发（development）、Bug 修复、Review、重构、发布 |
| `skills/core/` | 项目核心技能规范和技术规则（含 MCP 工具） |
| `skills/dev-*/` | 面向工具的 skill adapter，引用 workflow 和 core skills |
| `rules/` | 项目红线、高风险规则、生成文件规则、多端规则 |
| `project/` | Agent 编码前需要读取的**项目事实源**（接入时重写为本项目实际） |
| `templates/` | 页面、API、PR、Review、发布、报告等输出模板 |
| `hooks/` | Hook 策略、风险文件清单和校验清单 |
| `enhancements/<name>/` | 可选增强包（多项目/Schema/主题/监控，按需） |
| `docs-guide/` | 工程指南（从 flavor 带入的通用篇） |

## 工具入口策略

| 工具 | 使用方式 | 生成入口 |
| --- | --- | --- |
| Codex | 读根 `AGENTS.md` + `.agents/skills/dev-*` | 无 |
| Claude Code | `/dev-*` slash skills | 本地 `.claude/skills/dev-*`（`pnpm ai:setup-adapters` 生成，不入库） |
| Trae | `.trae/rules/project_rules.md` 路由 | 无 |
| CodeBuddy | `.codebuddy/rules/` + `.codebuddy/skills/dev-*` | 入库生成 |
| Cursor | `.cursor/rules/*.mdc` 索引 | 无 |

## 校验

修改 adapter / workflow 路由 / core skill 映射后：

```bash
pnpm check:adapters         # 或 node scripts/ai-hooks/sync-adapters.mjs
pnpm ai:setup-adapters      # 或 node scripts/ai-hooks/setup-adapters.mjs（首次或 dev-* 变更后）
```

## 接入新项目时

1. `.agents/project/*` 必须**按本项目实际重写**（骨架是占位）—— 可对 AI 说「执行 project-bootstrap-skill」自动分析生成。
2. 占位符 `<PLACEHOLDER:>` 按 `CHECKLIST.md`（项目根）填值。
3. 完成后跑 `check:adapters` 确认 adapter 一致。
