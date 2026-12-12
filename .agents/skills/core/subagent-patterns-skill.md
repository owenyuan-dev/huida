---
applicable_flavors: [<FRAMEWORK>, admin-naive]
---

# Subagent Patterns Skill

## 1. Skill 目标

本 Skill 用于规范 AI 何时把任务委派给 subagent（独立 worker）、如何写委派 prompt，以及哪些任务不该委派。

Skill 与 Subagent 是两层不同机制：

| 机制 | 作用 | 上下文 |
| --- | --- | --- |
| **Skill** | 把专家知识注入主 agent 上下文 | 共享主上下文 |
| **Subagent** | 派出独立 worker 执行隔离任务 | 独立上下文窗口，只把结论返回主 agent |

本项目的 core skill 解决「怎么做」，本 skill 解决「哪些任务值得委派出去、怎么委派」。

## 2. 适用场景

- 任务需要读取大量文件但主 agent 只需要结论（如全仓库搜索、依赖梳理）。
- 任务可独立完成，不依赖主 agent 的中间产物。
- 任务会显著膨胀主上下文（token 消耗大），但产出只是一份清单或判断。
- 需要并行展开多个互不依赖的探查方向。

### 不适用

- 有依赖的串行任务（B 需要 A 的输出）→ 主 agent 顺序执行，不要委派。
- 高风险链路决策（登录 / 支付 / 订单 / 钱包 / 全局 request·store）→ 委派只做信息收集，决策权留在主 agent + 人工。
- 需要直接落地代码的实现任务 → subagent 只负责调研 / 验证，代码由主 agent 在已确认范围写。
- 简单单文件查找 → 主 agent 直接用 Grep / Glob 更快。

## 3. 委派判定准则

满足以下条件时考虑委派（满足越多越值得）：

1. **独立性**：任务可自包含完成，无需主 agent 喂中间结果。
2. **上下文隔离收益**：预计读取大量文件（如 > 10 个、或全仓库扫描），但主 agent 只需最终结论。
3. **结论导向**：产出是清单、判断、摘要，而非需要逐行 review 的代码。
4. **可并行**：存在多个互不依赖的探查方向，可同时派出多个 subagent。

不满足独立性时，改为顺序执行；不满足上下文隔离收益时（任务很小），主 agent 直接做更高效。

## 4. 委派 prompt 写法

委派 prompt 必须自包含（subagent 起步时没有主对话上下文），包含：

```text
目标：一句话说清要解决什么。
范围：限定搜索 / 读取的目录或文件模式，避免漫无目的。
输入：已知的关键信息（如要找的 pattern、要对比的两份内容）。
约束：只读、不改文件；不落地代码；最多读多少文件。
期望输出：明确格式（清单 / 表格 / 判断 + 依据），并说明「不需要输出什么」。
```

示例（全仓库 VAF 残留扫描）：

```text
目标：找出仓库内所有违反项目技术栈边界的通用 VAF 残留。
范围：src/ 目录下所有 .ts / .vue 文件，排除 src/types/（自动生成）。
查找：
  - src/composables/ 目录或引用
  - src/stores/ 目录或引用（注意区分 src/store/ 是合法的）
  - 自封装 request.ts（非 <HTTP_LAYER>）
  - 页面或组件内直接调用 原生请求
约束：只读，不修改任何文件。
输出：表格，列 = 文件路径、问题类型、行号、建议。不要贴大段代码。若无问题，明确回复「未发现」。
```

## 5. 本项目典型委派场景

| 场景 | 委派方向 | 配合 skill |
| --- | --- | --- |
| 全仓库搜 `原生请求` / VAF 残留（`src/composables`、`src/stores`、自封装 `request.ts`） | 只读搜索 | `api-skill.md`、`review-skill.md` |
| OpenAPI 类型 diff：`src/types/`（生成）vs `src/typings/`（手写）一致性 | 对比分析 | `api-skill.md` |
| 设计稿 vs 实现像素级 diff（截图比对、布局核对） | 验证 | `ui-verification-skill.md`、`mcp-tools-skill.md` |
| 跨模块 pattern 一致性（如 <BUSINESS_DOMAINS> / <BUSINESS_DOMAINS> / <BUSINESS_DOMAINS> 列表分页写法是否统一） | 一致性排查 | `composables-skill.md`、`<FRAMEWORK>-skill.md` |
| 大范围重构前的依赖图谱（谁引用了某组件 / hook / store） | 依赖梳理 | 对应对象 skill |
| 平台 API 散落扫描（`wx.*` / `my.*` / `tt.*` / `plus.*` / `window.*` 是否绕过 nativeBridge） | 合规扫描 | `nativebridge-skill.md`、`platform-rules.md` |
| 主题 token 硬编码扫描（`#fff` / `#333` / `#666` 等是否未用语义 token） | 合规扫描 | `ui-style-skill.md` |
| 复杂功能 / PRD 的 WBS 任务分解规划（产出阶段拆解 + 涉及文件 + 待确认问题文档） | 规划 agent（`planner`，**shared 层**） | `workflow-orchestration-skill.md`、`development.md` |
| 无设计稿时从需求 / PRD 生成移动端 UI 方案（布局草图 + 设计规范） | 设计 agent（`ui-ux-designer`，**uni-app flavor 层**） | `design-analysis-skill.md`、`ui-style-skill.md` |
| 大范围只读调研：引用/使用方分析、死代码与重复分析、依赖归属、产物核对 | 调研 agent（`code-researcher`，**uni-app flavor 层**） | `context-economy-skill.md` |
| 大 diff / 合并审查：sprint 合并、release 合并、交付物、大 PR 的六维度 + 跨端专项审查 | 审查 agent（`diff-reviewer`，**uni-app flavor 层**） | `code-review-skill.md` 六维度；跨端陷阱清单内嵌于其定义 |
| 文档一致性审计：dev-* 变更后路由文档同步核对、口径漂移扫描 | 审计 agent（`docs-sync-auditor`，**uni-app flavor 层**） | 检查单真源 = 根 `AGENTS.md` 同步检查单 |
| Vitest 用例补齐：单元/组件测试编写 + 自跑验证（只写测试文件，交付回主流程 review） | 测试 agent（`test-writer`，**uni-app flavor 层**） | `testing-skill.md` |

> 内置 subagent 共 **6 个**（定义位置：`shared/agents/planner.md` + `flavors/uni-app/agents/` 其余 5 个，经 `pnpm ai:setup-adapters` 三端同步到 `.claude/.codebuddy/.trae/agents/`）。除 `test-writer`（只写测试文件）外均「只输出结论/文档，不落地代码」，业务代码由主 agent 在已确认拟改文件清单内完成——`test-writer` 是该红线的显式例外。命名注：调研 agent 定名 `code-researcher` 以避开 CodeBuddy 内置同名 `code-explorer`（见 §7）。admin-naive 场景可参照这 4 个新角色在本仓或目标项目补通用版定义。

## 6. 并行 vs 顺序

- **并行**：多个 subagent 任务互不依赖（如同时扫 VAF 残留 + 平台 API 散落 + token 硬编码）。一次发起多个委派，等全部返回。
- **顺序**：后一个任务需要前一个的结论（如先梳依赖图谱，再决定重构范围）。主 agent 拿到第一个结论后再派第二个。

判断口诀：**有依赖串行，无依赖并行**。

## 7. 工具映射（参考）

本 skill 保持工具中立，不同 AI 工具的委派入口名称不同，但机制一致：

| 工具族 | 委派入口 | 说明 |
| --- | --- | --- |
| ZCode | `Agent` 工具（`subagent_type`，如 `Explore`） | `Explore` 为只读搜索 agent，适合本 skill 大部分场景 |
| Claude Code | Task tool / subagent / agent team | subagent 同步、agent team 异步 |
| CodeBuddy | `task` 工具（`subagent_name`，项目内置 6 个：`planner` / `ui-ux-designer` / `code-researcher` / `diff-reviewer` / `docs-sync-auditor` / `test-writer`） | `code-explorer` 为 CodeBuddy **内置**只读探索 agent（与项目 `code-researcher` 定位相邻）；项目内置 agent 分工见 §5 |
| Cursor / 其他 | 按工具自身机制 | 原则一致：独立上下文、只返回结论 |

具体语法以当前所用工具为准；本 skill 只约束「判定与 prompt 规范」，不绑定单一工具语法。

## 8. 禁止事项

- 禁止把高风险链路的最终决策委派给 subagent（subagent 只收集信息，决策 + 人工复核在主流程）。
- 禁止让 subagent 直接落地业务代码（实现由主 agent 在已确认拟改文件清单内完成）。
- 禁止委派有依赖的串行任务当并行跑（会导致基于不完整信息行动）。
- 禁止写模糊委派 prompt（如「帮我看看这个项目有什么问题」），必须有明确目标、范围、输出格式。
- subagent 返回的结论仍需主 agent 结合项目上下文判断，不盲信。
