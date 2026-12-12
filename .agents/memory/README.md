# Memory（项目 AI 记忆）

> `.agents/memory/` 是项目 AI 记忆的**单一事实源**：踩坑根因、非平凡决策、跨会话约束、架构状态变更。进 git，团队与多工具共享。

本目录是 `.agents/` 的核心组成之一，与 `.agents/skills/dev-*`（adapter）同构：源在这里（进 git），Claude Code 私有路径退为运行时镜像（同步生成）。

## 为什么单独成目录

`.agents/` 哲学是「单一事实源 + 多工具共享 + 进 git」。Claude Code 原生的 memory 默认写在用户家目录（`~/.claude/projects/<hash>/memory/`），**不进 git、Codex/Trae/CodeBuddy/Cursor 全部读不到**。这导致团队其他工具/成员重复踩坑，且 Claude 换机器即丢全部记忆。本目录把 memory 收编进仓库，让所有工具共享同一份。

## 目录结构

```
.agents/memory/
├── README.md          ← 本文件（机制文档）
├── MEMORY.md          ← 索引：一行一条，recall 入口（Claude Code SessionStart 自动注入）
└── <slug>.md          ← 各条 memory，一篇一事实
```

## frontmatter 规范

每条 `<slug>.md` 顶部 YAML frontmatter：

```yaml
---
name: <short-kebab-case-slug>       # 与文件名一致
description: <one-line summary>      # 用于 recall 相关性判断
metadata:
  node_type: memory                  # Claude Code 私有字段，保留兼容
  type: project                      # user | feedback | project | reference
  originSessionId: <uuid>            # Claude Code 私有字段（会话 UUID，非凭证），保留兼容
---
```

- `metadata.type` 语义：
  - `user` — 用户是谁（角色、专长、偏好）
  - `feedback` — 用户给的工作指导（含 why）
  - `project` — 进行中的工作 / 目标 / 约束（非代码或 git 可推断的）
  - `reference` — 外部资源指针（URL、看板、工单）
- `node_type` / `originSessionId` 是 Claude Code recall 机制私有字段，对其他工具无用但**必须保留**——删了会破坏 Claude recall 兼容。

正文用 `[[other-slug]]` 链接相关 memory（双向召回）。链接可指向尚不存在的 slug（标记待写，不算错误）。

## 写入流程（关键）

**本项目 memory 真源 = `.agents/memory/`，写入请写这里，勿写 `~/.claude/...`。**

1. AI 评估某事实值得沉淀（见 `.agents/skills/core/memory-skill.md` 的「何时存」判据）。
2. 用 Write 工具写到 `.agents/memory/<slug>.md`。
3. 在 `MEMORY.md` 追加一行索引：`- [标题](<slug>.md) — hook`。
4. 运行 `pnpm ai:setup-adapters` 把真源正向同步到 Claude 私有路径，recall 才能读到。

> Claude Code 的 harness 默认指令指向私有路径，本目录 + `memory-skill.md` + 根 `AGENTS.md` 共同**覆盖**该默认：写真源，再同步。

## 与 Claude Code 私有路径的关系

| 维度 | `.agents/memory/`（真源） | `~/.claude/projects/<hash>/memory/`（镜像） |
| --- | --- | --- |
| 位置 | 项目仓库 | 用户家目录 |
| 进 git | ✅ | ❌（gitignore） |
| 谁写 | AI / 人 | 同步脚本生成，**勿手改** |
| 谁读 | 所有工具直接读 | Claude Code recall 自动读 |
| 维护 | 单一事实源 | `pnpm ai:setup-adapters` 正向同步维持 |

关系等同 `.agents/skills/dev-*`（源）→ `.claude/skills/dev-*`（本地生成镜像）。

## 多工具共享

| 工具 | 读取方式 |
| --- | --- |
| Claude Code | 同步镜像 + SessionStart 自动 recall `MEMORY.md` |
| Codex | 直接读 `.agents/memory/`（任务相关时按需） |
| Trae / CodeBuddy / Cursor | 直接读 `.agents/memory/` |

非 Claude 工具没有自动 recall，靠任务相关时主动读 `MEMORY.md` 索引 → 按需读单条。

## 命令清单

| 命令 | 作用 |
| --- | --- |
| `pnpm ai:setup-adapters` | 正向同步：`.agents/memory/` → Claude 私有路径（含 dev-* adapter / agents 生成） |
| `pnpm ai:memory-pull` | 反向回流：私有路径里真源缺失的新文件 cp 回 `.agents/memory/`（兜底） |
| `pnpm ai:memory-check` | 校验：两端文件集合一致性，漂移则提示 |

## 与其他目录的边界

| 目录 | 定位 | 与 memory 的区别 |
| --- | --- | --- |
| `.agents/plans/` | 任务执行计划 | 临时、任务完归档；memory 是长期事实、跨任务召回 |
| `.agents/sdd/` | 需求变更规格 | 结构化设计契约；memory 是碎片踩坑/决策 |
| `.agents/project/` | 编码前必读事实源 | 权威、结构化、主动读；memory 是隐性、被动召回 |
| `CLAUDE.md`（根/模块） | 项目规范权威源 | 规范；memory 是 AI 工作记忆（git log 看不出的 why） |
| handoff（OS temp） | 单次会话交接 | 不进仓、一次性；memory 进 git、跨会话 |

写入/维护规范见 `.agents/skills/core/memory-skill.md`。
