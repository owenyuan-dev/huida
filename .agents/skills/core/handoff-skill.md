---
applicable_flavors: [<FRAMEWORK>, admin-naive]
---

# Handoff Skill（会话交接）

> 本地化自 Matt Pocock `handoff`。把当前会话压缩成交接文档，供下一个会话 / agent 继续。

## 1. Skill 目标

把长会话压缩成一份交接文档，让一个全新的 agent（无上下文）能无缝接手。避免上下文丢失、重复摸索。

## 2. 适用场景

- 长任务跨会话继续（context 接近上限）。
- 交班给同事或另一个 AI 工具。
- 复杂任务阶段性总结存档。

## 3. 核心原则

1. **存 OS temp，不进仓库**：交接文档写到 OS temp（`%TEMP%/handoff-<时间戳>.md`），不污染工作区。
2. **不重复已有 artifact**：plan / PRD / ADR / commit / diff 里已有的内容，**引用路径**而非复制。
3. **脱敏**：剔除 API key / 密码 / 个人信息 / 生产密钥。
4. **含"建议 skills"段**：指明接手 agent 应读哪些 skill / workflow。

## 4. 交接文档结构

```md
# Handoff: <任务名>
> 生成时间 / 当前会话进度

## 任务目标
（一句话 + 引用 PRD / issue / plan 路径）

## 已完成
- ...（引用 commit / plan 状态，不复制细节）

## 进行中
- 当前卡在哪 / 下一步是什么

## 关键决策与约束
- ...（引用 ADR / CONTEXT.md / 规范文档）

## 待确认问题
- ...

## 建议 Skills / Workflow
- 入口：dev-xxx
- 必读 core skill：xxx-skill.md
- 关联：.agents/plans/active/<scope>/xxx.md

## 环境与命令
- 复现 / 验证命令、环境变量提示
```

## 5. 与项目衔接

- 引用 plan：`.agents/plans/active/<scope>/` 的 plan 文件（含 Status / Changed Files / Validation）。
- 引用规范：`CLAUDE.md`、模块级 `CLAUDE.md`、`docs/guide/`。
- 引用历史：近期 `git log` / commit hash。
- 接手入口：指明用哪个 `dev-*` workflow adapter（dev-development / dev-bugfix / dev-refactor / dev-pr-review / dev-release）。

## 6. 禁止事项

- 禁止把交接文档写进仓库工作区（必须 OS temp）。
- 禁止复制已有 artifact 内容（只引用路径）。
- 禁止包含未脱敏的密钥 / 凭证 / 个人信息。
- 禁止遗漏"建议 skills"段（接手 agent 靠它快速进入正确 workflow）。
