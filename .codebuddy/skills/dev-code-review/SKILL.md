---
name: dev-code-review
description: "通用代码审查命令入口。路由到 core/code-review-skill.md 通用方法论（6 维度 checklist + 三遍扫描法 + 严重级别分类）。适用于代码自审、PR 质量放大、安全/性能审计。触发词：code review、代码审查、质量检查、安全审计、性能审计、自审、CR。"
---

# Code Review（命令入口 · 引用 core/code-review-skill）

> 薄入口：通用代码审查方法论正文统一在 `.agents/skills/core/code-review-skill.md`。本 adapter 提供 `/dev-code-review` 命令入口与触发词路由，不重复维护方法论正文。
>
> 与其他 `dev-*` adapter 路由到 `.agents/workflows/*` 不同，本 adapter 路由到 `core/code-review-skill.md`——因为代码审查是通用方法论（非项目工作流），归 core 层。

## 执行流程

1. 读方法论真源：`.agents/skills/core/code-review-skill.md`
2. 按三遍扫描法执行（First 高层结构 → Second 逐行 → Third 边界加固）
3. 每条评论带严重级别标签：`[CRITICAL]` / `[MAJOR]` / `[MINOR]` / `[NIT]`
4. 产出审查报告，含 `Summary / Changed Files / Risks / Tests / Human Review Focus`

## 定位

- **通用能力层**：Security / Performance / Correctness / Maintainability / Testing / Accessibility 六维度，跨技术栈通用。
- **与 `dev-pr-review` 组合**：`dev-pr-review` 是项目守门员（技术栈合规 / 红线 / 残留检测），`code-review` 是质量放大器（通用维度）。完整 PR Review 两步都做（见 core/code-review-skill §15）。
- **强制自审**：所有代码修改 / 新增完成后必做（见 `.agents/rules/project-rules.md`「编码约束」），纯文档 / 注释 / 配置文案修改可豁免；高风险链路或复杂逻辑变更须完整执行五维度 checklist。

## 关联

- 方法论真源：`.agents/skills/core/code-review-skill.md`
- 项目守门员：`dev-pr-review` → `.agents/workflows/pr-review.md`
- 强制自审约束：`.agents/rules/project-rules.md`「编码约束」
- DoD 联动：`workflows/development.md` §10/§13、`bugfix.md` §13、`refactor.md` §8、`hooks/validation-checklist.md`
