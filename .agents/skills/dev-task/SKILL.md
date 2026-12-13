---
name: dev-task
description: "任务系统操作统一入口：查看、领取、流转、评论、提测与工时。按项目 task-system 配置选择 provider；已装插件时路由到对应插件命令；未配置时只输出人工清单，不臆造状态。触发词：领取任务、我的任务、任务状态、提测流转、记工时、任务暂停。"
metadata:
  applicable_flavors: "all"
---

# Task（任务系统 Provider 契约入口）

> 任务系统不是核心依赖。本入口定义统一契约与通道纪律，具体系统由 `plugins/<provider>/` 或项目适配实现。

## 1. Provider 解析

1. 读取 `.agents/project/task-system.md` 中的 `provider` 与状态映射表。
2. `provider = jira` 且 `.agents/skills/dev-jira/SKILL.md` 存在 → 转 `dev-jira`。
3. `provider = github-issues` 且 `.agents/skills/dev-github/SKILL.md` 存在 → 转 `dev-github`。
4. 其他已配置 provider → 读取 `.agents/plugins/<provider>/README.md` 或项目适配说明。
5. 未配置或 `provider = none` → **人工模式**：仅输出结构化待办与建议动作，绝不写入或编造状态。

## 2. 标准能力契约

| 操作 | 语义 | 最低要求 |
| :--- | :--- | :--- |
| `list` / `info` | 查看任务、子任务与当前状态 | 只读通道 |
| `claim` | 领取任务并切入进行中 | 用户确认 + 幂等 |
| `transition` | 状态流转（开始/暂停/提测/完成） | 读状态映射 + `dry-run` 先行 |
| `comment` | 追加自测报告、阻塞或提测备注 | 用户确认 + 防重复评论 |
| `worklog` | 工时建议或登记 | 建议只读，写入需逐条确认 |
| `submitTest` | 写提测备注并流转状态 | 前置已过 `dev-gate dod` 判 Go |

## 3. 通道与安全纪律

- **读写分离**：查询走只读通道；任何状态写操作必须先展示拟改字段/状态，经用户确认后执行，批量写先跑 `dry-run`。
- **职责边界**：质量判定归 `dev-gate`、Git 操作归 `git-delivery`，本入口不越界代做。
- **凭据安全**：凭据只从环境变量或本地忽略文件读取，严禁写入仓库、日志或任务评论。
- **降级透明**：工具不可用或权限不足时直接报告阻塞并给出人工操作清单，严禁臆造成功。
