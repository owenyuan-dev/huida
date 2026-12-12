---
applicable_flavors: [<FRAMEWORK>, admin-naive]
---

# Architecture Audit Skill（架构体检）

> 本地化自 Matt Pocock `improve-codebase-architecture`。扫描"深模块化"机会，产出可视化体检报告供人工抉择。

## 1. Skill 目标

系统性扫描代码库的架构摩擦（浅模块、缺 locality、紧耦合、难测），提出 **deepening opportunities**（把浅模块变深的重构），产出可视化报告供人工抉择。**不直接改代码**。

## 2. 适用场景

- dev-refactor 大范围结构优化、技术债盘点。
- `scheduled-audit-skill.md` 周期巡检的架构维度。
- 模块膨胀、维护成本上升时的体检。

### 不适用

- 局部 bug 修复 → dev-bugfix。
- 单文件优化 → dev-refactor 小范围。

## 3. 前置依赖

- 读 `codebase-design-skill.md` 拿到深模块词汇（Module / Depth / Seam / Adapter / Locality）——评估必须用这套术语，不漂移到 component / service。
- 若存在 `CONTEXT.md` / `docs/adr/`（见 `domain-modeling-skill.md`），先读——领域语言给"好 seam"命名，ADR 记录不可重新裁决的决策。

## 4. 流程

### 4.1 探索（Explore 子代理）

用 Agent 工具 `subagent_type=Explore` 走查代码库，找摩擦点：

- 理解一个概念要在多个小模块间反复跳？
- 哪里是**浅模块**（接口几乎和实现一样复杂）？
- 哪里为可测抽了纯函数，但真 bug 藏在调用方式里（无 locality）？
- 紧耦合模块在哪里跨 seam 泄漏？
- 哪些部分未测或难通过当前接口测？

对疑似浅模块施**删除测试**：删掉它，复杂度是消失（转发层）还是在调用点重现（有价值）？

### 4.2 产出 HTML 体检报告

写自包含 HTML 到 **OS temp 目录**（不污染仓库）：`%TEMP%/architecture-review-<时间戳>.html`。

- 用 Tailwind（CDN）布局 + Mermaid（CDN）画关系图。
- 每个候选一张卡：**Files / Problem / Solution / Benefits（按 locality + leverage 说明）/ 前后对比图 / 推荐强度**（Strong / Worth exploring / Speculative）。
- 结尾给 **Top recommendation**：先做哪个、为什么。
- **ADR 冲突**：候选与现有 ADR 矛盾时，仅在摩擦足够大、值得重开 ADR 时才呈现，并显式标注。

### 4.3 盘问选定项

用户选一个候选后，转 `grilling-skill.md` 走设计树——约束、依赖、加深后的模块形状、seam 背后是什么、哪些测试存活。

决策结晶时联动 `domain-modeling-skill.md`：新命名概念入 CONTEXT.md；用户因硬理由否决时提议 ADR。

## 5. 输出与产物

- **报告路径**：OS temp 的 HTML 绝对路径（告知用户，可选自动打开）。
- **不产代码改动**：本 skill 只体检 + 提议，执行走 dev-refactor。
- **可关联**：候选可记入 `docs/guide/17-tech-debt.md`（项目技术债清单）。

## 6. 与项目衔接

- 词汇：必须先读 `codebase-design-skill.md`。
- 盘问：`grilling-skill.md`。
- 领域：`domain-modeling-skill.md`（CONTEXT.md / ADR）。
- 子代理规范：`subagent-patterns-skill.md`。
- 产出落地：候选纳入 `docs/guide/17-tech-debt.md`，执行走 dev-refactor。

## 7. 禁止事项

- 禁止在报告里直接给出新接口实现（只提议方向，细节走 grilling）。
- 禁止把报告写进仓库工作区（必须 OS temp）。
- 禁止重新裁决已有 ADR（除非摩擦足够大且显式标注）。
- 禁止用 component / service / API 替代深模块词汇。
