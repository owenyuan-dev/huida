---
alwaysApply: true
---

# CodeBuddy 项目规则入口

> `.agents/` 是团队 AI 工作流和项目规则的唯一维护源。CodeBuddy 只做入口路由，不复制 workflow 正文。
> CodeBuddy 可直接使用 `.codebuddy/skills/dev-*` 项目 skill 入口；这些入口由 `.agents/skills/dev-*` 生成，不手改。

## AI Workflow Router

开始任何任务前，先按任务类型选择 `dev-*` 工作流，再读取内部 workflow 和必读 skills。

| 任务类型 | 团队使用入口 | 内部 Workflow | 必读 Skill |
|----------|----------|----------|-----------|
| 开发（新功能 / PRD / 新页面 / 新组件 / 接口 / 需求分析） | `dev-development` | `.agents/workflows/development.md` | workflow-orchestration, vue3-typescript, <FRAMEWORK>, api（+ 对象对应 skill） |
| Bug 修复 | `dev-bugfix` | `.agents/workflows/bugfix.md` | review, testing（+ 问题对应 skill） |
| 重构 / 优化（结构优化 / 性能优化 / 包体优化 / 流程优化） | `dev-refactor` | `.agents/workflows/refactor.md` | vue3-typescript, review, testing（+ 对象对应 skill） |
| 代码评审 / 提交前审查 / PR Review | `dev-pr-review` | `.agents/workflows/pr-review.md` | review, testing（+ diff 对应 skill） |
| 发布 | `dev-release` | `.agents/workflows/release.md` | release, testing, git-mr, env-debug, monitoring |

## CodeBuddy 用法示例

```text
请使用 dev-development 工作流，基于 Vue3 + <FRAMEWORK> + <HTTP_LIB> 开发：...
```

## 执行约束

- 先识别任务类型，再读取对应 `.agents/workflows/*.md`、`.agents/skills/core/*.md`、`.agents/rules/*.md` 和 `.agents/project/*.md`。
- 项目 rules 入口：`.agents/rules/README.md`、`.agents/rules/project-rules.md`。
- 项目上下文入口：`.agents/project/README.md`、`.agents/project/project-overview.md`、`.agents/project/folder-structure.md`。
- Core skills 入口：`.agents/skills/README.md`。
- 技术栈对齐：<HTTP_LIB>(<HTTP_LAYER>) + `src/api`、`src/hooks`、`src/store`(<STORE_LAYER>)、`src/typings`(+`src/types` 自动生成)、<UI_LIB>（目录与模块划分按所选 flavor README / `.agents/project/folder-structure.md`）。
- 禁止自封装 request 绕过 <HTTP_LAYER>；禁止页面直写原生请求；目录命名以 folder-structure 登记为准，勿混用。
- 不手改生成文件：完整清单见 `.agents/rules/generated-files-rules.md`。
- 高风险链路（登录/支付/订单/钱包/优惠券/权限/全局 request/store）标记 High Risk + 人工复核。
- 产出含：Summary / Changed Files / Platform Risks / Tests / Validation / Human Review Focus。
