---
name: dev-pr-review
description: "Vue3 PR/合并前审查工作流（对照 PR diff 产出 Review Result + Merge Suggestion）。触发词：review、检查 PR、PR 审查、提交前审查、提交代码审查。（日常代码自审/安全性能审计走 dev-code-review。）"
---

# PR Review（Tool adapter · 引用 .agents/workflows）

> 薄入口：正文流程统一在 `.agents/workflows/pr-review.md`。Agent 通过项目路由或 skill 入口路由到本 workflow adapter。
> 本文件是工具 adapter 单一源，可通过 `pnpm ai:setup-adapters` 生成本地 `.claude/skills/dev-pr-review/SKILL.md` 与 `.codebuddy/skills/dev-pr-review/SKILL.md`。

## 执行流程

1. 读主流程：`.agents/workflows/pr-review.md`
2. 读必读 skills：`review-skill.md`、`testing-skill.md`（均在 `.agents/skills/core/` 下）
3. 按 workflow 执行，产出标准格式（含 Summary / Changed Files / Platform Risks / Tests / Validation / Human Review Focus）

## 强制约束（技术栈对齐）

> 具体技术栈由所选 flavor 注入（<FRAMEWORK>：Alova/<UI_LIB>/<CSS_SOLUTION>；admin-naive：axios 或 alova/naive-ui）。以下为跨场景通用约束。

- 统一请求层 `<HTTP_LIB>`（`<HTTP_LAYER>`）+ `src/api`、`src/hooks`、`src/store`（`<STORE_LAYER>`）、`src/typings`（+ `src/types` 自动生成）。
- 不手改生成文件（清单见 `<GEN_FILES>` 与 `.agents/rules/generated-files-rules.md`）。
- 高风险链路（登录/支付/订单/钱包/优惠券/权限/全局 request/store）标记 High Risk + 人工复核。
- 场景专属约束（<FRAMEWORK> 禁 VAF 残留 / admin 路由守卫等）见所选 flavor 的 README。
