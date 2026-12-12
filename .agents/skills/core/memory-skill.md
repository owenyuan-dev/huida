---
applicable_flavors: [uni-app, admin-naive]
---

# Memory Skill（记忆沉淀）

> 定义「什么值得作为 memory 沉淀、写在哪、怎么维护、何时清理」。memory 是项目最贵的隐性知识库——把 git log 看不出的「为什么」固化下来，跨会话/跨工具/跨人共享。

## 1. Skill 目标

把踩坑根因、非平凡决策、跨会话约束沉淀为可召回的长期事实，避免：

- 同一类坑被不同人/不同工具/不同会话重复踩；
- Claude 换机器即丢全部记忆；
- 团队其他工具（Codex/Trae/CodeBuddy/Cursor）看不到经验。

## 2. 适用场景（何时存）

存 memory 的判据——**git log / CLAUDE.md / 代码本身看不出，且未来会再用到**：

- **踩坑根因**：报错真因、构建陷阱、平台怪行为、库的边界用法。
- **非平凡决策**：为什么选 A 不选 B、为什么这段代码「看着冗余但不能动」。
- **架构状态**：某体系当前推进到哪、下一步是什么。
- **跨会话约束**：用户明确的工作偏好/红线（如「不要自动跑 dev」「验收交人工」）。

### 不适用（何时不存）

- 代码结构、过往修复、git history、CLAUDE.md 已记录的（这些仓库本身就记录了）。
- 一次性对话细节、临时调试过程。
- 可从类型/接口/配置直接推断的事实。
- 敏感凭证（密钥、AppID、生产地址）——永不入 memory。

> 拿不准时问自己：「半年后换个人，仓库里除了这条 memory，还有别处能查到这个 why 吗？」能查到就别存。

## 3. 核心原则

1. **一篇一事实**：一个 memory 文件只讲一件事/一个决策/一个坑，便于精准召回。多事实拆多篇 + `[[link]]` 互链。
2. **写真源**：写到 `.agents/memory/`（进 git），**不写 Claude 私有路径**（见 §5）。
3. **给 why 不给 what**：代码改了什么是 what（git diff 有），为什么这么改、为什么不那么改才是 memory 的价值。
4. **绝对日期**：相对时间（「今天」「上周」）转绝对（`2026-07-12`），召回时不歧义。
5. **链接 liberally**：`[[other-slug]]` 关联相关 memory；指向尚不存在的 slug 也行（标记待写）。
6. **更新优于新建**：已有 memory 覆盖同一事实时，更新它而非新建；发现某条已过时/错误，改它或删它。

## 4. frontmatter 与索引规范

每条 `<slug>.md`：

```yaml
---
name: <short-kebab-case-slug>       # 与文件名一致
description: <one-line summary>      # recall 相关性判断依据
metadata:
  node_type: memory                  # Claude 私有，保留
  type: project                      # user | feedback | project | reference
  originSessionId: <uuid>            # Claude 私有（会话 UUID），保留
---

<正文：事实 + Why + How to apply>
<feedback/project 类型：跟 **Why:** 和 **How to apply:** 行>
<关联：[[other-slug]]>
```

- `metadata.type`：`user`（用户画像）/ `feedback`（工作指导，含 why）/ `project`（工作目标约束）/ `reference`（外部资源指针）。
- `node_type` / `originSessionId` 是 Claude Code recall 私有字段，**勿删**（破坏兼容）。

`MEMORY.md` 索引一行一条：

```markdown
- [标题](<slug>.md) — 一句话 hook
```

新增 memory 必须同步追加索引行——这是 Claude SessionStart recall 的入口。

## 5. 写入目标（覆盖 harness 默认）

**本项目 memory 真源 = `.agents/memory/`，写入请写这里。**

Claude Code 的 harness 默认指令指向 `~/.claude/projects/<project-hash>/memory/`（用户家目录、不进 git）。本项目**覆盖**该默认：

- Write 工具的 `file_path` 用 **`.agents/memory/<slug>.md`**（项目仓库内，进 git）。
- **不要**写 `~/.claude/projects/.../memory/` 那条私有路径。

写完两步收尾：

1. 更新 `.agents/memory/MEMORY.md` 索引（追加一行）。
2. 提示用户跑 `pnpm ai:setup-adapters`（或会话内自动同步）→ 正向同步到私有路径，recall 才生效。

> 兜底：若发现某条 memory 已被写到私有路径（harness 默认行为漏网），跑 `pnpm ai:memory-pull` 回流到真源。`pnpm ai:memory-check` 可查两端漂移。

## 6. 与项目其他载体的边界

| 载体 | 何时用 | 与 memory 的区别 |
| --- | --- | --- |
| `.agents/plans/` | 任务执行计划 | plan 临时、完则归档；memory 长期、跨任务召回 |
| `.agents/sdd/` | 需求变更规格契约 | 结构化设计文档；memory 是碎片 why |
| `.agents/project/` | 编码前必读事实源 | 主动读的权威源；memory 是按需召回的隐性知识 |
| `CLAUDE.md`（根/模块） | 项目规范 | 稳定规范；memory 是演进中的工作记忆 |
| handoff（OS temp） | 单次会话交接 | 不进仓、一次性；memory 进 git、持久 |

原则：内容已稳定到「该写进 CLAUDE.md/project」的成熟度，就升级过去；memory 保留「还在演进、或属于 why 不属于 what」的部分。

## 7. 过期清理

memory 引用的文件路径、函数名、flag 可能随演进失效。清理联动 `scheduled-audit-skill.md`：

- 周期巡检时抽检 memory：引用的 `file:line` / 函数 / 配置项是否仍存在。
- 失效的：标注 `[失效 YYYY-MM-DD]` 或直接改写/删除。
- 与现状矛盾的：改它（memory 说「应做 X」但代码已是 Y）——以代码为准，更新 memory 或归档。
- recall 到的 memory 若命名了文件/函数/flag，回答前先核实再引用。

## 8. 禁止事项

- 禁止把 memory 写进 Claude 私有路径（破坏单一源）。
- 禁止一篇多事实（拆开 + 链接）。
- 禁止存敏感凭证 / AppID / 生产地址。
- 禁止复制 plan / CLAUDE.md / git diff 已有的内容（只引用路径）。
- 禁止新建与已有 memory 重复的条目（先查 `MEMORY.md` 索引，更新优于新建）。
- 禁止删 frontmatter 里的 `node_type` / `originSessionId`（Claude recall 兼容）。

## 9. 关联

- 机制文档：`.agents/memory/README.md`（目录结构 / frontmatter / 多工具共享 / 命令）。
- 同步脚本：`scripts/ai-hooks/setup-adapters.mjs`（正向）/ `sync-memory.mjs`（反向 + 校验）。
- 过期清理：`scheduled-audit-skill.md`（周期巡检联动）。
- 跨会话交接：`handoff-skill.md`（单次交接，OS temp，与 memory 互补）。
