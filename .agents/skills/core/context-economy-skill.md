---
applicable_flavors: [<FRAMEWORK>, admin-naive]
---

# Context Economy Skill

## 1. Skill 目标

本 Skill 用于约束 AI 在本项目协作中**用最少的上下文（token）完成同等质量的任务**。上下文是有限资源：大文件全量读取、重复搜索、把文件内容贴进对话都会挤占有效信息、拖慢响应、推高成本。本 Skill 把"省 token"从隐性习惯升级为可执行规则。

> 与运行时性能的区别：`performance-skill.md` 关心 App 的包体/首屏/setData；本 Skill 关心 **AI 协作过程的上下文成本**，二者不混。

## 2. 适用场景

- 任何需要读取 / 搜索代码的任务。
- 大范围梳理、跨模块 / 跨模块分析。
- 长会话、多阶段任务、需要持续保留上下文。
- 委派子 agent 做扇出搜索。

### 不适用

- 运行时性能优化 → `performance-skill.md`
- 代码结构重构与简化 → `refactor.md`
- 文档查询 → `mcp-tools-skill.md`（Context7）
- 子 agent 委派判定与 prompt 写法 → `subagent-patterns-skill.md`

## 3. 核心原则

```text
先定位后读取      Grep/Glob 锁定文件与行号，再 Read 精准取段
专用工具优先      Read/Write/Edit/Grep/Glob 优于 cat/grep/find
按需加载          按路由读必读 skill，不一次性读全部 core skill
隔离大范围搜索    扇出搜索交给子 agent，只回结论不回文件堆
并行独立调用      无依赖的工具调用放同一 block 并行，减少往返
```

## 4. 推荐做法

### 4.1 定位与读取

- 先 `Grep` / `Glob` 确定**文件路径与行号**，再 `Read` 精准读取；避免"先读整个目录再找"。
- 长文件用 `Read` 的 `offset` / `limit` 只取需要的段落；确需整体理解时再全读。
- **不重复读取已编辑的文件做验证**：Edit / Write 失败会直接报错，harness 会追踪文件状态，复读既浪费又冗余。
- 引用代码用 `file_path:line_number`（可点击），**不把大段源码贴进对话**。

### 4.2 工具选择

| 场景 | 用 | 不用 |
| --- | --- | --- |
| 内容搜索 | `Grep` | shell `grep` / `rg` |
| 文件查找 | `Glob` | shell `find` |
| 读文件 | `Read` | shell `cat` / `head` / `tail` |
| 改文件 | `Edit` / `Write` | shell `sed` / `awk` |

shell 搜索结果不集成权限 UI、不带回链接，且常产出噪声，优先用专用工具。

### 4.3 设计文件（.pen）

- `.pen` 是加密文件，**只走 Pencil MCP**（`get_editor_state` → `batch_get` → 必要时 `get_screenshot`）。
- **禁止**对 `.pen` 使用 `Read` / `Grep`：既读不出内容，又会把乱码灌进上下文。详见 `mcp-tools-skill.md`。

### 4.4 Skill / 文档加载

- 任务开始按 `.agents/skills/README.md` 路由读**必读** skill，按需补读专项 skill，**不一次性读全部 core skill**（当前 26+ 个，持续增长）。
- 长流程文档按需读对应小节，不盲目全读。
- Context7 单问题查询 ≤ 3 次（见 `development.md` §7）。

### 4.5 子 agent 隔离大范围搜索

- 从 token 经济角度：预计读取大量文件但只需结论的任务，委派子 agent（独立上下文），避免文件 dump 膨胀主对话。
- **何时委派、prompt 写法、并行 / 顺序判定**见 `subagent-patterns-skill.md`，本节不重复。
- 核心守则：子 agent 只回结论，不回文件全文；主对话保留判断与决策。

### 4.6 并行与往返

- 无依赖的工具调用放在**同一个 block** 并行发出（如多个 Read、多个 Grep）。
- 有依赖的调用等上一轮结果再发，不要盲发。
- 减少来回确认：能从代码 / 上下文 / 合理默认推断的，直接做并说明，不反复问。

### 4.7 对话卫生

- 不复述已确立的事实、不重开已定的决策。
- 总结性输出聚焦"改了什么、为什么、风险"，不流水账式罗列过程。
- 长任务用 TodoList / plan 追踪，不用大段文字描述进度。

## 5. Review Checklist

```text
[ ] 是否先 Grep/Glob 定位再 Read，而非盲目全读
[ ] 长文件是否用 offset/limit 取段
[ ] 是否复读了已编辑文件或已知事实
[ ] 是否用专用工具代替了 cat/grep/find
[ ] .pen 是否只走了 Pencil MCP
[ ] skill 是否按路由按需加载，而非全量读取
[ ] 大范围搜索是否交给子 agent 且只收结论
[ ] 独立调用是否并行发出
[ ] 引用代码是否用 file:line 而非整段粘贴
```

## 6. 禁止事项

- 禁止对 `.pen` 文件使用 `Read` / `Grep`。
- 禁止复读刚编辑的文件来"确认改动生效"。
- 禁止把大段源码 / 大目录列表贴进对话充当上下文。
- 禁止一次性读取全部 core skill"以防万一"。
- 禁止用 shell `cat`/`grep`/`find` 替代专用工具（除非专用工具确无法完成）。
- 禁止让子 agent 把搜索到的文件全文回传到主对话。

## 7. 关联 workflow

- 所有 workflow 通用（`development.md` / `bugfix.md` / `refactor.md` / `pr-review.md` / `release.md`）。
- 与 `mcp-tools-skill.md`（Pencil / Context7 使用）、`workflow-orchestration-skill.md`（渐进加载）、`subagent-patterns-skill.md`（子 agent 委派细节）互补。
