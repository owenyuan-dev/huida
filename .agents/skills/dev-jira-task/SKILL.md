---
name: dev-jira-task
description: "Jira 领取任务与状态操作（阶段②）：WIP 检查、领取任务切「处理中」（子任务+主任务）、每日工时记录、阻塞暂停标记。查询走 jira-workflow MCP（mcp__jira-workflow__*），状态流转走 CLI 人工确认。触发词：领取任务、开始任务、我的任务、记工时、任务暂停、WIP 检查。"
---

# Jira Task（Tool adapter · 引用 .agents/workflows）

> 薄入口：正文流程统一在 `.agents/workflows/jira-ops.md`。Agent 通过项目路由或 skill 入口路由到本 workflow adapter。
> 本文件是工具 adapter 单一源，可通过 `pnpm ai:setup-adapters` 生成本地 `.claude/skills/` 与 `.codebuddy/skills/` 副本。

## 执行流程

1. 读主流程：`.agents/workflows/jira-ops.md`（§1 通道约定、§2 命令速查、§3 串接红线）
2. 领取任务链：`wip_check`（MCP）确认 WIP ≤2 → `start SAAS-XXXX-NN`（CLI，确认后执行）→ 提醒建分支 `feature/vx.y/SAAS-XXXX-NN-desc`
3. 工时链：优先 `worklog_suggest`（MCP，只读建议）→ 用户逐条确认后 `worklog`（CLI）或 `log_worklog`（MCP 最小写）
4. 阻塞链：`transition --to 暂停 --comment 原因`（CLI）+ 提醒 @ 相关人并同步前端经理

## 强制约束

- 领取（切处理中）是用户明确指令后的动作；工时建议**只建议不写入**，逐条确认
- MCP 未注册/CLI 未安装时按 jira-ops.md §5 降级，不臆造 Jira 状态
- 本入口不做需求拆分（归 `dev-requirement-breakdown`）、不做提测流转（归 `dev-jira-submit-test`）
