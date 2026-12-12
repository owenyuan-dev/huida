---
name: dev-release
description: "Vue3 发布检查工作流。触发词：发布、上线、release、回滚、发版。"
---

# Release（Tool adapter · 引用 .agents/workflows）

> 薄入口：正文流程统一在 `.agents/workflows/release.md`。Agent 通过项目路由或 skill 入口路由到本 workflow adapter。
> 本文件是工具 adapter 单一源，可通过 `pnpm ai:setup-adapters` 生成本地 `.claude/skills/dev-release/SKILL.md` 与 `.codebuddy/skills/dev-release/SKILL.md`。

## 执行流程

1. 读主流程：`.agents/workflows/release.md`
2. 读必读 skills：`release-skill.md`、`testing-skill.md`、`git-mr-skill.md`、`env-debug-skill.md`、`pre-release-review-skill.md`（上线 gate）、`git-release-merge-skill.md`（生产合并）（均在 `.agents/skills/core/` 下）
3. 按 workflow 执行，产出标准格式（含 Summary / Changed Files / Platform Risks / Tests / Validation / Human Review Focus）
4. **上线 gate 编排**：发布检查完成后，按 `pre-release-review-skill.md` 7 步做上线前审查，产出**分端/分平台 Go / Conditional Go / Hold / No-Go / Kill** 判定（多端项目按端、admin 双平台项目按平台）；No-Go / Kill 禁止发布；gate 判 Go 后生产合并走 `git-release-merge-skill.md`

## 强制约束（技术栈对齐）

> 具体技术栈由所选 flavor 注入（<FRAMEWORK>：Alova/<UI_LIB>/<CSS_SOLUTION>；admin-naive：axios 或 alova/naive-ui）。以下为跨场景通用约束。

- 统一请求层 `<HTTP_LIB>`（`<HTTP_LAYER>`）+ `src/api`、`src/hooks`、`src/store`（`<STORE_LAYER>`）、`src/typings`（+ `src/types` 自动生成）。
- 不手改生成文件（清单见 `<GEN_FILES>` 与 `.agents/rules/generated-files-rules.md`）。
- 高风险链路（登录/支付/订单/钱包/优惠券/权限/全局 request/store）标记 High Risk + 人工复核。
- 场景专属约束（<FRAMEWORK> 禁 VAF 残留 / admin 路由守卫等）见所选 flavor 的 README。
