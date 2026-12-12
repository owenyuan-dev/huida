---
name: dev-test-impact
description: "提测影响范围与回归测试重点清单生成入口。路由到 core/test-impact-skill.md：扫描本次 git diff（覆盖前端页面、后端接口契约、数据库迁移与跨端分支），产出结构化六段回归指引。触发词：测试重点清单、提测清单、影响范围、测试影响分析、回归重点。"
---

# Test Impact（命令入口 · 引用 `core/test-impact-skill.md`）

## 执行流程

1. 读真源：`.agents/skills/core/test-impact-skill.md`
2. 前置核验：建议在 `dev-pre-test-check` 准入通过后执行。
3. 界定修改基线（按任务号 `<ISSUE-KEY>` 聚合多提交 / 分支 `git merge-base` 对比 / Bug 修复增量模式）。
4. 依次完成：修改界定 → 按前后端/数据库域分类 → 接口契约与迁移提取 → 引用链传递影响面推导 → 输出六段式回归测试重点清单，经人工确认后归档或同步至任务单。
