---
name: dev-post-development-retrospective
description: "开发后复盘命令入口（blameless postmortem）。路由到 core/post-development-retrospective-skill.md：迭代交付后对照开发前计划，偏差量化+5why归因+经验沉淀+反哺DoR/DoD。触发词：开发后复盘、迭代复盘、项目复盘、经验总结、post-mortem、回顾。"
---

# Post-Development Retrospective（命令入口 · 引用 core/post-development-retrospective-skill）

> 薄入口：方法论正文在 `.agents/skills/core/post-development-retrospective-skill.md`。本 adapter 提供 `/dev-post-development-retrospective` 命令入口与触发词路由，不重复正文。
>
> 路由到 core（非 workflow）——复盘是通用方法论（blameless postmortem）。

## 执行流程

1. 读真源：`.agents/skills/core/post-development-retrospective-skill.md`
2. 按 6 阶段（计划vs实际对照 / 偏差分析 / 5why 归因 / 经验沉淀 / 改进 backlog / 纠正回路）
3. 产出复盘报告 + 改进 backlog + 反哺 DoR/DoD（闭环）

## 定位

- **业界对标**：Google SRE blameless postmortem（blameless + psychological safety + action items owned/trackable/widely shared）
- **与 `scheduled-audit` 边界**：本 skill = 迭代交付**总结复盘**（人工深度归因）；`scheduled-audit-skill` = 自动巡检 / 度量
- **反哺闭环（关键）**：复盘结论更新 `pre-development-review` 的 DoR + `pre-test-check`/`pre-release-review` 的 DoD，让方法论越用越准

## 关联

- 真源：`.agents/skills/core/post-development-retrospective-skill.md`
- 区别于：`scheduled-audit-skill.md`（自动巡检）
- 反哺对象：`pre-development-review-skill.md` / `pre-test-check-skill.md` / `pre-release-review-skill.md`
- 路由：`skills/README.md` 路由表
