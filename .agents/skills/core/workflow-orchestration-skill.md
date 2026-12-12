---
applicable_flavors: [<FRAMEWORK>, admin-naive]
---

# Workflow Orchestration Skill

## 1. Skill 目标

本 Skill 用于规范 AI 在项目任务中的通用编排方式：先判断任务类型和需求完整度，再选择 `.agents/workflows/*` 中的项目 workflow，最后按「研究 -> 构思 -> 计划 -> 执行 -> 优化 -> 评审」推进。

本 Skill 只约束任务推进节奏，不替代业务 workflow 和专项技术 skill。

## 2. 适用场景

- 新功能 / PRD / 新页面 / 新组件。
- 需求讨论和方案迭代。
- 从已确认方案进入编码实施。
- 跨多个文件或多个模块的复杂任务。
- AI 流程建设、workflow / skill 文档调整。

### 不适用

- 具体技术实现规范（Vue 语法、组件、API、样式等）→ 对应专项 core skill
- 代码正确性评审 → `review-skill.md`
- 发布检查与回归 → `release-skill.md`、`testing-skill.md`
- 本 Skill 只管「任务推进节奏」，不定义业务实现细节

## 3. 输入类型判断

开始任务前先判断用户输入属于哪一类，并在需要时简要说明判断结果：

```text
需求规划类型：
用户提出新功能、PRD、项目构想、流程建设或需要制定计划。

讨论迭代类型：
用户要求继续讨论、调整、完善已有方案或规划文档。

执行实施类型：
用户明确要求按方案开始编码、修复、重构、接入或落地文档变更。

检查评审类型：
用户要求 review、发布检查、回归检查或风险扫描。
```

判断后必须路由到现有项目 workflow，而不是新建独立流程：

| 输入类型 | 优先 workflow |
| --- | --- |
| 需求规划类型 | `development.md`（需求规划型分支：分析 + 方案，不编码） |
| 讨论迭代类型 | 原 workflow 继续执行，更新待确认问题和任务拆分 |
| 执行实施类型 | 按任务对象选择 `development.md` / `bugfix.md` / `refactor.md` |
| 检查评审类型 | `pr-review.md` / `release.md` |

## 4. 需求完整度评分

对于需求规划和新功能任务，进入技术方案前先评估需求完整度，满分 10 分：

```text
目标明确性：0-3 分，是否说明要解决什么问题。
预期结果：0-3 分，是否说明成功标准和交付物。
边界范围：0-2 分，是否说明涉及和不涉及的模块。
约束条件：0-2 分，是否说明平台、性能、业务或时间约束。
```

评分处理：

```text
9-10 分：可直接进入方案设计。
7-8 分：可继续推进，同时列少量待确认问题。
5-6 分：只做分析和方案草案，关键问题确认前不大规模编码。
0-4 分：先要求补充目标、范围和验收标准。
```

技术栈、项目结构、开发命令、编码规范应从本仓库上下文自动获取，不作为用户必须补充的信息。

## 5. 六阶段推进

复杂任务按以下阶段推进。小任务可以合并阶段，但不能跳过风险识别、拟改文件和验证说明。

```text
研究：
理解需求，读取对应 workflow / skill / 项目上下文，识别缺失信息和风险。

构思：
给出可行方案。存在明显技术分歧时至少列两个方案并说明取舍。

计划：
把选定方案拆成文件、函数、状态、接口、组件、验证步骤。编码前列拟改文件。

执行：
按计划小步修改。不得引入与项目栈不一致的目录或请求层。

优化：
检查本次改动是否有重复、低效、过度抽象、类型不清、平台风险遗漏。

评审：
对照 workflow Definition of Done 输出结果、风险、测试和人工复核重点。
```

## 6. 阶段门禁与产物

阶段标签用于复杂任务、跨文件任务、多人/多 AI 协作任务。普通小修可以不在每条回复中机械输出标签，但内部执行顺序必须保持一致。

### 6.1 研究

目标：确认任务是否足够清楚，避免带着错误假设进入实现。

必须完成：

```text
[ ] 判断输入类型：需求规划 / 讨论迭代 / 执行实施 / 检查评审
[ ] 路由到对应 `.agents/workflows/*`
[ ] 读取对应 workflow 和必读 skills
[ ] 需求完整度评分，或说明该任务为何可跳过评分
[ ] 识别主包 / 模块 / shared / workflow scope
[ ] 识别是否需要 SDD change
[ ] 识别高风险链路和平台风险
```

输出建议：

```md
## 输入类型判断
## 需求完整度评分
## 已读取上下文
## 影响范围
## 待确认问题
```

低于 7 分时，先提出阻塞问题；7-8 分可继续推进，但必须保留待确认项。

### 6.2 构思

目标：给出方案取舍，而不是直接进入编码。

必须完成：

```text
[ ] 至少给出推荐方案；存在明显分歧时给出两个以上方案
[ ] 说明每个方案的优点、风险和适用场景
[ ] 标注是否涉及公共组件、全局 store、全局 request、配置、生成文件
[ ] 明确推荐方案和选择理由
```

输出建议：

```md
## 方案一
## 方案二
## 推荐方案
## 取舍理由
```

### 6.3 计划

目标：把方案拆到可执行粒度，编码前先列拟改文件。

必须完成：

```text
[ ] 列出新增 / 修改 / 不手改生成文件
[ ] 每个文件说明作用、风险、是否需要人工确认
[ ] 拆分原子任务：文件、函数/组件/hook/API、逻辑概要、预期结果
[ ] 引入新依赖 / 不确定 API 时用 Context7 核查（见 mcp-tools-skill）
[ ] 写明验证命令和人工验证路径
[ ] 如需可追踪计划，创建 `.agents/plans/active/<scope>/YYYY-MM-DD_HHMMSS_<任务名>.md`
[ ] 如需 SDD，创建或引用 `.agents/sdd/changes/<change-id>/`
```

计划阶段禁止输出大段完整业务代码，除非用户明确只要示例。

### 6.4 执行

目标：按已确认范围小步落地。

必须完成：

```text
[ ] 只改计划内文件；新增风险文件前先说明
[ ] 遵守项目目录：`src/hooks`、`src/store`、`src/api`、`src/http`、`src/typings`
[ ] 不引入 `src/composables`、`src/stores`、自封装 `request.ts`、页面 `原生请求`
[ ] 不手改 `src/types/`、`src/<路由配置>`、`src/<应用配置>`、`env/.env.project`
[ ] 关键里程碑更新 plan 状态；没有 plan 的任务在回复中说明进度
```

执行中若发现原计划错误，先更新影响范围和拟改文件，再继续。

### 6.5 优化

目标：只检查本次变更，不做无关重构。

必须检查：

```text
[ ] 是否有重复逻辑可以收敛
[ ] 是否有过度抽象或不必要新概念
[ ] 类型是否清晰，是否存在无意义 any / as any
[ ] loading / empty / error / cleanup 是否遗漏
[ ] 多端差异和高风险链路是否已标注
[ ] 是否需要补充测试或人工验证
```

优化建议必须说明收益和风险。高风险链路不自动改策略，只给建议和人工复核点。

### 6.6 评审

目标：对照计划和 DoD 给出结论。

必须输出：

```md
## Summary
## Changed Files
## Platform Risks
## Tests / Validation
## Human Review Focus
```

如果任务创建了 plan：

```text
[ ] 更新 Status、Validation、Archive Notes
[ ] 完成后从 active 移到 archive/<scope>/
[ ] 若关联 SDD，同步 `.agents/sdd/changes/<change-id>/tasks.md`
```

## 7. 用户确认与反馈节奏

项目采用“必要确认”，不采用外部工作流中“每一步都必须请求确认”的强制循环。

必须等待用户确认的场景：

- 需求完整度低于 7 分，且缺失信息会影响方案正确性。
- 需要修改高风险链路：登录、支付、订单、钱包、优惠券、权限、全局 request/store、发布配置。
- 需要新增依赖、改构建配置、改多项目配置或生成脚本。
- 计划外扩大范围，或要触碰公共组件 / 全局逻辑。
- 用户明确要求先规划、不要编码。

可直接推进的场景：

- 低风险文档、局部修复、明确的小范围实现。
- 用户已经明确要求执行。
- 缺失信息不影响当前可验证的小步改动。

## 8. 时间戳规则

需要写入文件名、plan 元数据、归档记录、复盘记录时，必须从系统命令获取当前时间，不能猜测。

PowerShell 示例：

```powershell
Get-Date -Format 'yyyy-MM-dd HH:mm:ss'
Get-Date -Format 'yyyyMMdd-HHmm'
Get-Date -Format 'yyyy-MM-ddTHH:mm:sszzz'
```

时间戳用途：

- `.agents/plans/active/<scope>/YYYY-MM-DD_HHMMSS_<任务名>.md`
- `.agents/plans/archive/<scope>/*`
- plan 的 `Created At` / `Updated At`
- 归档说明和复盘记录

## 9. 任务计划存放规则

需要落盘的任务计划统一放在 `.agents/plans/`，不按 AI 工具拆目录。

```text
.agents/plans/
├── active/
│   ├── main/
│   ├── <MODULES>/<name>/
│   ├── shared/
│   └── workflow/
└── archive/
    ├── main/
    ├── <MODULES>/<name>/
    ├── shared/
    └── workflow/
```

scope 判断：

| Scope | 使用场景 |
| --- | --- |
| `main` | 主包页面，通常对应 `src/pages/*` |
| `<MODULES>/<name>` | 模块页面和模块私有组件 / hooks |
| `shared` | `src/api`、`src/http`、`src/hooks`、`src/store`、公共组件、`config/projects` |
| `workflow` | `.agents`、AI hooks、adapter、规则、模板 |

Plan 文件必须包含：

```md
## Metadata
- Status:
- Workflow:
- Scope:
- AI Tools:
- Related SDD Change:
- Created At:
- Updated At:

## Requirement Understanding
## Impact Scope
## Step Plan
## Changed Files
## Validation
## Platform Risks
## Human Review Focus
## Archive Notes
```

## 10. 项目化落地规则

- `.agents/workflows/` 是流程正文唯一维护位置。
- `.agents/skills/dev-*` 是工具 adapter，只引用 workflow 和 core skills。
- 不把外部工作流中的 `.zcf/plan`、`.claude/plan` 作为本项目默认产物；需要可追踪计划时使用 `.agents/plans/`，大型需求和高风险变更同时使用 `.agents/sdd/`。
- `.agents/plans/active/` 存放进行中任务，按 `main/`、`<MODULES>/<name>/`、`shared/`、`workflow/` 归类；完成后移入 `.agents/plans/archive/<scope>/`，文件名 `YYYY-MM-DD_HHMMSS_<任务名>.md`。
- `.agents/sdd/` 只记录规格化需求变更，不和 `.agents/plans/` 合并；plan 中通过 `Related SDD Change` 关联 SDD change-id。
- 不复制多套完整 workflow 到不同工具目录；通过 adapter 或脚本同步薄入口。
- 新增或调整 workflow / skill 后，应同步检查 `.agents/skills/README.md` 路由。

## 11. 输出要求

最终输出必须包含项目统一字段：

```md
## Summary

## Changed Files

## Platform Risks

## Tests / Validation

## Human Review Focus
```

涉及流程建设或文档调整时，额外说明：

```md
## Workflow Integration

## Follow-up Maintenance
```

## 12. 禁止事项

- 禁止绕过项目 workflow 直接套用外部通用流程。
- 禁止把未确认的需求当成确定结论。
- 禁止在计划阶段写大量完整代码。
- 禁止新增 `.zcf/plan`、`.claude/plan` 作为项目规范源。
- 禁止复制三套相同 workflow 正文到 Codex / Claude / Trae 目录。
- 禁止把所有任务都强制落盘；低风险小任务可以只在对话和最终输出中记录。
- 禁止把 `.agents/plans/` 当成 SDD 规格源，或把 `.agents/sdd/` 当成过程流水账。
