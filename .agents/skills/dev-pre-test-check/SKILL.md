---
name: dev-pre-test-check
description: "提测前检查命令入口（DoD gate）。路由到 core/pre-test-check-skill.md：自测后、提测前，对照开发前计划+验收标准，输出 Go/Conditional Go/Hold/No-Go + 阻断项。触发词：提测前检查、提测前对比、提测门禁、提测评审、测试准入、提测检查。"
---

# Pre-Test Check（命令入口 · 引用 core/pre-test-check-skill）

> 薄入口：方法论正文在 `.agents/skills/core/pre-test-check-skill.md`。本 adapter 提供 `/dev-pre-test-check` 命令入口与触发词路由，不重复正文。
>
> 路由到 core（非 workflow）——质量 gate 是通用方法论（DoD）。

## 执行流程

1. 读真源：`.agents/skills/core/pre-test-check-skill.md`
2. 按 7 步检查（范围完成度 / 验收对照 / 风险闭环 / 自测覆盖 / 接口契约 / 阻断项 / 判定）
3. 产出提测前检查报告 + Go / Conditional Go / Hold / No-Go 判定 + 阻断项清单

## 定位

- **业界对标**：DoD gate（提测准入）+ Phase-Gate 决策选项（Go / Conditional Go / Hold / No-Go）
- **与 `git-test-reset` 边界**：本 skill = 提测**质量 gate**（能否提测）；`git-test-reset-skill` = 提测 **git 操作**（reset test 分支）
- **闭环**：开发前（`dev-pre-development-review`）→ 提测 gate（本）→ 上线 gate（`dev-pre-release-review`）→ 复盘（`dev-post-development-retrospective`）

## 关联

- 真源：`.agents/skills/core/pre-test-check-skill.md`
- 提测 git 操作：`git-test-reset-skill.md`
- 成对 skill：`dev-pre-development-review` / `dev-pre-release-review` / `dev-post-development-retrospective`
- 路由：`skills/README.md` 路由表
