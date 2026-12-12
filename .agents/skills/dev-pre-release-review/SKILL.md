---
name: dev-pre-release-review
description: "上线前审查命令入口（DoD gate）。路由到 core/pre-release-review-skill.md：Bug修复后、上线前，对照上架清单+Bug回归+四端就绪，分端 Go/Hold/No-Go/Kill。已并入 dev-release 编排，本命令仅用于只做 gate、不走完整发布流程的场景。触发词：上线前审查、上线前对比、发布前审查、上线门禁、release审查、发版前检查。"
---

# Pre-Release Review（命令入口 · 引用 core/pre-release-review-skill）

> 薄入口：方法论正文在 `.agents/skills/core/pre-release-review-skill.md`。本 adapter 提供 `/dev-pre-release-review` 命令入口与触发词路由，不重复正文。
>
> 路由到 core（非 workflow）——上线 gate 是通用方法论（DoD）。**已并入 `dev-release` 编排**（`dev-release` 端到端发布自动含本 gate 判定）；本命令保留为「只做 gate」的单段专项入口，不走完整发布流程时用（如：复用既有发布产物，单独把关）。

## 执行流程

1. 读真源：`.agents/skills/core/pre-release-review-skill.md`
2. 按 7 步检查（Bug 回归 / 上架清单 / 多端就绪 / 版本证书 / 风险终评 / 回滚预案 / 分端判定）
3. 产出上线前审查报告 + 分端 Go / Conditional Go / Hold / No-Go / Kill

## 定位

- **业界对标**：DoD gate（上线）+ Phase-Gate（Go / Conditional Go / Hold / No-Go / Kill，分端）
- **与 release/app-review/git-release-merge 边界**：本 skill = 上线**审查 gate**（对照开发前上架清单 + Bug + 四端就绪）；`release-skill` = 发布检查操作；`app-review-skill` = 提审资质；`git-release-merge-skill` = git 操作
- **已并入 dev-release 编排**：端到端发布走 `/dev-release` 自动含 gate；本 `/dev-pre-release-review` 用于只需 gate 判定、不走完整发布流程的场景
- **前端聚焦**：前端配置（manifest / 证书 / 版本号 / 隐私）核查；运维发布（提交审核）不在范围

## 关联

- 真源：`.agents/skills/core/pre-release-review-skill.md`
- 发布操作：`release-skill.md` / `git-release-merge-skill.md`
- 提审资质：`app-review-skill.md`
- 成对 skill：`dev-pre-development-review` / `dev-pre-test-check` / `dev-post-development-retrospective`
- 路由：`skills/README.md` 路由表
