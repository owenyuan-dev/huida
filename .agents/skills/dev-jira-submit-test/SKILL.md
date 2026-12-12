---
name: dev-jira-submit-test
description: "Jira 提测状态流转（阶段④）：自测报告生成 → 提测说明（字段自动推导）→ 一键提测（自测子任务关单+Checklist 评论+主任务转「提测」+群通知文案），dry-run 先行。前置硬依赖：pre-test-check gate 判 Go 且 git-test-reset 已完成（提测前检查走 dev-pre-test-check）。触发词：转提测、提测流转、一键提测、提测说明、自测报告。"
---

# Jira Submit-Test（Tool adapter · 引用 .agents/workflows）

> 薄入口：正文流程统一在 `.agents/workflows/jira-ops.md`。Agent 通过项目路由或 skill 入口路由到本 workflow adapter。
> 本文件是工具 adapter 单一源，可通过 `pnpm ai:setup-adapters` 生成本地 `.claude/skills/` 与 `.codebuddy/skills/` 副本。

## 执行流程

1. 读主流程：`.agents/workflows/jira-ops.md`（§3.1 提测四步链红线）
2. **前置确认（不可跳）**：`pre-test-check` gate 已判 Go（Hold/No-Go 禁止提测）且 `git-test-reset` 已完成——未满足先回 `/dev-pre-test-check`，本入口不代判质量
3. 自测报告：`selftest-report SAAS-XXXX --run-checks`（Jira 子任务完成度 + Git 提交 + lint/type-check/test 实测），用户补人工判定后 `--comment` 发布
4. 提测流转：`submit-test SAAS-XXXX --dry-run` 预演 → 用户确认输出无误 → 正式执行 → 群通知文案交用户发群（@测试负责人）
5. 仅需说明不动状态时用 `submit-note SAAS-XXXX --comment`

## 强制约束

- 红线：自测未过禁止提测；未改 Jira 状态 = 未提测；dry-run 必先行
- 修 Bug 转回测试同链路：`transition --to 修复中` → 修复自测 → `submit-test <BUG-KEY>`
- 质量判定（gate）/ git 操作（reset）/ Jira 流转（本入口）三段分离，不越界代做
