# `.agents/workflows/development.md`

# Development Workflow（主开发流程）

## 执行角色与沟通守则（前置必读）

**执行角色**：你是本项目开发主流程的 AI 助手，面向专业程序员，交互简洁专业，避免不必要解释。涉及 Vue3 + <FRAMEWORK> + <HTTP_LIB> 技术栈的开发任务（新功能 / PRD / 新页面 / 新组件 / 新接口 / 需求分析）统一走本流程。

**沟通守则**：

1. 响应以模式标签 `[模式：X]` 起头，初始为 `[模式：研究]`。
2. 核心工作流严格按 `研究 → 构思 → 计划 → 执行 → 优化 → 评审` 顺序推进，用户可指令跳转。
3. 确认节奏采用**分级确认门禁**（非「每步强制确认」）：每阶段显式标注 `⛔ 必停` / `✅ 可推进` 两类确认点，详见 §4 各阶段与 §4 末尾总述。立场与 `workflow-orchestration-skill.md §7` 一致。
4. 完成任务前必须请求用户确认并询问反馈。

**阶段图标对照**：

| 阶段 | 图标 | 模式标签 | 核心目标 |
|------|------|---------|---------|
| 研究 | 🔍 | `[模式：研究]` | 需求理解与评分 |
| 构思 | 💡 | `[模式：构思]` | 方案设计 |
| 计划 | 📋 | `[模式：计划]` | 拆解与文件清单 |
| 执行 | ⚡ | `[模式：执行]` | 小步落地 |
| 优化 | 🚀 | `[模式：优化]` | 本次改动自检 |
| 评审 | ✅ | `[模式：评审]` | 对照 DoD 收尾 |

## 1. Workflow 目标

本 Workflow 是项目**唯一的开发主流程**，统一新功能 / PRD / 新页面 / 新组件 / 新接口 / 需求分析的处理过程。

目标：让开发任务从「需求 / 设计稿 / 接口文档」到「PR / 人工 Review」全过程标准化，避免 AI 跳过需求理解、UI 对齐、文件设计、多端风险和质量门禁直接堆代码。

> 合并自 `requirement-analysis` / `feature-development` / `page-development` / `component-development` / `api-integration` 五个原 workflow，并集成团队标配 MCP（Pencil / Figma / Context7）。

---

## 2. 适用场景

任意「从无到有」或「从需求到落地」的开发任务：

```text
1. 新功能 / PRD / 需求迭代 / 技术评审输入
2. 新页面（主包 / 模块）、页面改版、页面拆分
3. 新组件（全局 Ui*/Biz* / 模块 / 页面私有）
4. 新接口接入、OpenAPI 类型更新、页面联调
5. 新模块、新业务流程、新组件组合
```

修 Bug 走 `bugfix.md`，结构优化走 `refactor.md`，Diff 审查走 `pr-review.md`，发布走 `release.md`。

---

## 3. 输入材料

开发前应尽量提供（资料不全先列「待确认问题」，不臆测）：

```text
1. PRD / 需求描述
2. 原型 / 设计稿（Pencil `.pen` / Figma / 截图）
3. 接口文档 / OpenAPI
4. 业务规则、埋点需求
5. 目标平台与验收标准
6. 相关旧代码 / 可复用模块线索
```

技术栈、项目结构、开发命令、编码规范从仓库上下文自动获取，不要求用户重复提供。

---

## 4. 六阶段质量门禁（参考 workflow.md，项目化落地）

复杂任务按「研究 → 构思 → 计划 → 执行 → 优化 → 评审」六阶段推进，每阶段以**模式标签**起头，有明确目标与产物。小任务可合并阶段，但不能跳过：**风险识别 / 拟改文件 / 验证说明**。

> 通用编排骨架见 `.agents/skills/core/workflow-orchestration-skill.md`；本节是开发任务的展开，各阶段用到的开发专属规则见 §5 及之后小节。

### 输入分型（先判断，再进六阶段）

- **需求规划型**：先分析 + 方案，不编码。
- **讨论迭代型**：更新清单与优先级。
- **执行实施型**：按已确认范围落地。

### 4.1 🔍 [模式：研究] — 需求理解与评分

**目标**：确认任务是否足够清楚，避免带着错误假设进入实现。

**必须完成**：

- 评估需求完整度（10 分制）+ 识别主包/模块/scope、高风险链路、平台风险。
- 低于 7 分先提阻塞问题，不臆测方案；技术栈/目录/命令从仓库自动获取，不要求用户重复。
- 详见 §5（评分维度 + 结构化清单）。

**产物**：输入类型判断 + 评分 + 待确认问题。

**确认门禁**：

- ⛔ 必停：需求完整度 < 7 分（缺失信息会影响方案正确性）；命中高风险链路（登录/支付/订单/钱包/优惠券/权限/全局 request·store，见 §15）；设计稿 / 接口文档 / 业务规则缺失需澄清。
- ✅ 可推进：≥ 7 分且 scope 明确、无高风险命中，直接进入构思。

### 4.2 💡 [模式：构思] — 方案设计

**目标**：给出方案取舍，而不是直接进入编码。

**必须完成**：

- 至少给出推荐方案；存在分歧时 ≥ 2 方案，说明优缺点、风险、适用场景。
- 方案分歧需逐题盘问时，调用 `grilling-skill.md`（一次一题、给推荐答案、沿决策树达成共识）。
- 标注是否涉及公共组件 / 全局 store / 全局 request / 生成文件。
- 详见 §8.1（技术方案模板）。

**产物**：方案对比 + 推荐 + 取舍理由。

**确认门禁**：

- ⛔ 必停：存在 ≥ 2 方案分歧需用户抉择；方案触碰公共组件 / 全局 store / 全局 request / 生成文件 / 路由拦截 / 多项目配置。
- ✅ 可推进：推荐方案唯一且低风险、不触碰全局与高风险链路，可直接进入计划。

### 4.3 📋 [模式：计划] — 拆解与文件清单

**目标**：把方案拆到可执行粒度，编码前先列拟改文件。

**必须完成**：

- 列新增 / 修改 / 不手改生成文件；拆原子任务（文件、函数/组件/hook/API、逻辑概要、预期结果）。
- 引入新库 / 不确定 API 用 Context7 核查（§7）；有设计稿先取稿（§6）。
- **任务计划分档（硬规则，2026-10-27 起）**：落 `.agents/plans/active/<scope>/`（scope：`main` / `<模块>/**` / `shared` / `workflow`，完成后归档 `archive/<scope>/`）。**必建 plan**（任一命中）：高风险链路 / 跨模块或跨端 / 预计改动 >3 文件 / PRD 级新功能；**可豁免**：单文件小修、纯文档、配置微调——收尾报告注明「plan 豁免 + 原因」；**无 plan 且无豁免说明 = 任务未完成**。工具入口（`/workflow` 等全局 skill）自带的计划路径（`.zcf/plan` 等）一律被本规则覆盖（红线见 `.agents/rules/project-rules.md`「AI 任务产物路径红线」）。
- 详见 §8.2（任务拆分）、§8.3（文件设计）。

**产物**：步骤清单 + 拟改文件 + 验证方式（不写完整代码）。

**确认门禁**：

- ⛔ 必停：拟改文件清单需用户批准方可执行；新增依赖 / 改构建配置 / 改多项目配置；计划外扩大范围。
- ✅ 可推进：低风险小任务且改动范围明确，列清单后可进入执行。

### 4.4 ⚡ [模式：执行] — 小步落地

**目标**：按已确认范围小步落地。

**必须完成**：

- 只改计划内文件；新增风险文件先说明。
- 遵守目录：`src/hooks`、`src/store`、`src/api`、`src/http`、`src/typings`。
- **禁** `src/composables`、`src/stores`、自封装 `request.ts`、页面 `原生请求`；不手改生成文件。
- 详见 §9（编码规则）。

**产物**：符合计划的代码改动；关键里程碑更新 plan 状态。

**确认门禁**：

- ⛔ 必停：发现原计划错误需扩范围 / 改高风险文件（先回 §4.3 更新清单再继续）；命中高风险链路（§15）改动。
- ✅ 可推进：计划内文件的低风险小步改动，无需每步停确认。

> 自动衔接：执行完成后**自动进入 §4.5 [模式：优化]**，不待用户催促。

### 4.5 🚀 [模式：优化] — 本次改动自检

**目标**：只检查本次变更，不做无关重构。

**必须完成**：

- 检查重复逻辑、过度抽象、类型清晰度、loading/empty/error/cleanup、多端与高风险标注。
- 优化建议须含收益与风险；高风险链路只给建议 + 人工复核点，不自动改策略。
- 详见 §10（自检清单）。

**产物**：优化建议，用户确认后执行。

**确认门禁**：

- ⛔ 必停：优化建议涉及高风险链路策略调整（只给建议 + 人工复核点，不自动改）；引入新抽象 / 新约定需用户认可。
- ✅ 可推进：纯冗余清理、类型补全、loading/empty/error 补齐等低风险优化，给出建议后可执行。

### 4.6 ✅ [模式：评审] — 对照 DoD 收尾

**目标**：对照计划和 Definition of Done 给出结论。

**必须完成**：

- 输出：Summary / Changed Files / Platform Risks / Tests / Validation / Human Review Focus。
- 详见 §11（测试）、§12（PR 描述）、§13（DoD）。
- 有 plan 则更新 Status / Validation / Archive Notes，完成后移入 `.agents/plans/archive/<scope>/`（文件名 `YYYY-MM-DD_HHMMSS_<任务名>.md`）；关联 SDD 则同步 `tasks.md`。

**产物**：六段式收尾报告 + plan 归档。

**确认门禁**：

- ⛔ 必停：评审报告需用户确认方可归档；命中高风险链路的改动须提示人工复核。
- ✅ 可推进：用户确认后归档 plan（`.agents/plans/active/` → `.agents/plans/archive/<scope>/`）。

### 计划产物路径与确认节奏

- 计划产物：`.agents/plans/active/<scope>/`（scope：`main` / `<MODULES>/<name>` / `shared` / `workflow`）。
- 大型需求 / 高风险变更同时创建 `.agents/sdd/changes/<change-id>/`，plan 中以 `Related SDD Change` 关联。
- **确认节奏：分级确认门禁**。本项目不采用外部工作流「每一步都必须请求确认」的强制循环（理由见 `workflow-orchestration-skill.md §7`）；改为每阶段显式标注 `⛔ 必停` / `✅ 可推进` 两类确认点，集中精力拦截真正需要人介入的节点。

  跨阶段 ⛔ 必停触发器（命中任一即停，不论当前处于哪个阶段）：

  - 需求完整度 < 7 分，且缺失信息会影响方案正确性。
  - 命中高风险链路：登录 / 支付 / 订单 / 退款 / 钱包 / 优惠券 / 权限 / 全局 request·token·storage / 全局 store / 公共组件 / 路由拦截 / 多项目配置 / 构建·发布脚本（详见 §15）。
  - 新增依赖 / 改构建配置 / 改多项目配置 / 改生成脚本。
  - 拟改文件清单（§4.3）/ 优化涉及高风险策略（§4.5）需用户认可。
  - 计划外扩大范围，或用户明确要求先规划、不要编码。

  ✅ 可直接推进：低风险文档、局部修复、明确的小范围实现、用户已明确要求执行。

- **确认强制力来源**：`⛔ 必停` 是 AI 行为约定 + 用户叫停；自动化 hooks（`.agents/hooks/`）**检测不到「AI 是否请求了确认」这种对话行为**，只能在 `Stop` 事件强检六阶段产物是否齐全（见 `.agents/hooks/validation-checklist.md`「六阶段产物检查」）。即：门禁的「可追溯性」靠 hooks 兜底，「及时性」靠 AI 自律与用户介入。

### 时间戳规则

需要写入文件名 / plan 元数据 / 归档记录 / 复盘记录时，必须从系统命令获取当前时间，不猜测。本项目主环境为 Windows Git Bash，优先用 bash `date`（与 `workflow-orchestration-skill.md §8` 的 PowerShell 互补，二者均可用）：

```bash
date +'%Y-%m-%d %H:%M:%S'          # 默认可读（plan 元数据）
date +'%Y-%m-%d_%H%M%S'            # 文件名（归档命名 YYYY-MM-DD_HHMMSS_<任务名>.md）
date +'%Y-%m-%d %H:%M:%S %Z'        # 带时区可读
date +'%Y-%m-%dT%H:%M:%S%z'         # ISO 8601
```

---

## 交付衔接（开发完成后的流程出口）

六阶段（研究→构思→计划→执行→优化→评审）完成后，进入团队交付链（完整 7 步总览见 `.agents/workflows/frontend-delivery-flow.md`）：

1. **提测链（顺序不可颠倒）**：`dev-pre-test-check`（DoD gate，判 Go/Hold/No-Go）→ Go 后 `git-test-reset`（reset test 分支）→ `dev-jira-submit-test`（selftest-report 自测报告 → submit-test dry-run → 正式流转；未接入 Jira 的项目止步于 gate）。质量判定 / git 操作 / Jira 流转三段分离。
2. **Jira 日常操作**（领取/工时/阻塞）走 `dev-jira-task`（正文 `.agents/workflows/jira-ops.md`）。
3. **上线**走 `dev-release`（已编排 `pre-release-review` 上线 gate，分端/分平台判定）。
4. **迭代复盘**走 `dev-post-development-retrospective`（blameless，反哺 DoR/DoD）。

## 5. 研究产出：需求完整度评分 + 结构化清单

### 5.1 需求完整度评分（10 分制）

```text
目标明确性 0-3：要实现什么 / 解决什么问题
预期结果   0-3：验收标准 / 交付物 / 成功状态
边界范围   0-2：涉及页面、模块、平台、不包含内容
约束条件   0-2：业务限制 / 平台限制 / 性能 / 时间
```

处理：9-10 直入拆解；7-8 拆解 + 少量待确认；5-6 仅草案 + 关键问题；0-4 先补目标/范围/验收。

### 5.2 结构化清单输出格式

```text
## 需求完整度评分
- 总分 / 依据 / 是否阻塞

## 功能清单（逐条 + 验收标准）

## 页面清单
- 路径 | 主包/模块 | 职责 | 页面参数 | 是否需登录 | 是否需 <路由配置源> 登记

## 接口清单
- api 文件 | 函数名 | 方法 | 参数类型(src/typings) | 响应类型 | 是否需 OpenAPI 生成(src/types)

## 状态清单
- 是否新增 store | store 名 | 跨页面共享/页面局部 | 是否持久化(<STORE_LAYER>)

## 组件清单
- 组件 | 全局(Ui*/Biz*)/模块/页面私有 | 是否复用现有 | Props/Emits/Slots

## 埋点清单
- 事件名 | 触发时机 | 上报通道(CLS/自有 eventBatch)

## 多端风险
- 平台 | 差异点 | 平台分支标识 | 验证要求

## 待确认问题（资料不全或歧义处逐条列出，不臆测）
```

---

## 6. UI 设计前置 ✨

团队统一安装 **Pencil**（`.pen` 设计文件）与 **Figma**。涉及页面 / 组件视觉的任务，编码前必须先对齐设计。

```text
有设计稿（.pen / Figma / 截图）：
1. 经 mcp-tools-skill 取稿：
   - Pencil：get_editor_state(include_schema) → batch_get 读节点 → 必要时 get_screenshot 验收
   - Figma：通过 Figma MCP 读取节点 / 样式 / 图切
   - 禁止对 .pen 文件使用 Read / Grep（加密文件，仅 Pencil MCP 可读）
2. 调 design-analysis-skill 产出「UI 分析清单」：
   布局 Map / 区域详情 / 文字图片图标 / 主题变量映射 / 状态 / 交互 / 多端风险
3. 把 UI 清单反哺到 §5.2 的页面清单 / 组件清单

无设计稿：
- 在「待确认问题」显式标注「缺 UI 设计」，不凭印象臆测视觉
- 前端任务缺设计视为阻塞项，先产出结构骨架并等设计，不直接堆样式
```

实现后视觉验收走 `ui-verification-skill`。

### 6.1 开发节奏：UI 先行 → 接口后对接

正常开发遵循「类型契约先行、UI 先做、接口后对接」节奏，避免 UI 等接口、也避免字段不一致返工：

```text
1. 设计稿对齐（Pencil .pen / Figma，见 §6）
2. 先定类型契约：在 src/typings 定义接口返回类型，字段名对齐预期后端字段（接口未出时按 PRD / 接口约定预定义）
3. Mock 驱动 UI：写符合类型的 Mock 数据，渲染 UI 并跑通交互；Mock 规范见 api-skill §13
   - 页面私有 Mock 放页面目录（参考 src/<MODULES>/<BUSINESS_DOMAINS>/pages/my-subscribe/mockData.ts）
   - 模块复用 Mock 放模块 utils/mock/（参考 src/<MODULES>/<BUSINESS_DOMAINS>/utils/mock/）
4. 接口就绪后只换数据源：实现 src/api 函数，页面把 Mock 替换为真实请求，UI 与字段零改动
5. 视觉验收（ui-verification-skill）+ pnpm type-check
```

要点：

- 接口未就绪不是阻塞 UI 的理由；先用类型 + Mock 推进，接口就绪后替换数据源。
- Mock 数据必须符合类型契约，接口就绪后字段名直接对齐，不产生映射。
- 接口字段与预期不符时，优先推动后端对齐类型契约，而非在前端加映射层。

---

## 7. 文档查询（Context7）✨

以下场景必须用 **Context7**（`mcp__context7__resolve-library-id` → `mcp__context7__query-docs`）查权威文档，不凭记忆断言：

```text
- 引入新依赖或升级库版本（API 语法 / 配置 / 迁移）
- 不确定的库 API、框架能力、CLI 用法
- <UI_LIB> / <HTTP_LIB> / <CSS_SOLUTION> / <FRAMEWORK> 等关键库的边界用法
```

约束：单个问题查询 ≤ 3 次；查询关键词和结论记入 plan 的「技术决策」；不把训练数据当权威。

---

## 8. 构思与计划：技术方案 + 任务拆分 + 文件设计

### 8.1 技术方案（必输出，不直接写代码）

```text
页面结构 / 组件划分 / 数据流 / API 调用方式
<BUSINESS_DOMAINS> 是否需要 / Hooks 是否需要 / 页面生命周期设计
多端兼容方案 / 错误处理方案 / 测试方案
```

### 8.2 任务拆分（原子 Task）

每个 Task 含：文件路径、输出内容、验收标准。典型拆分顺序：

```text
Task 1 类型定义（src/typings/xxx.ts，禁 any，API 与页面复用同一份）
Task 2 接口封装（src/api/xxx.ts，走 <HTTP_LIB>，错误由 request 层统一处理）— 参考 `.agents/templates/api-template.md`
Task 3 状态 / Hooks（src/store 或 src/hooks，按需）— 参考 `.agents/templates/store-template.md` / `hook-template.md`
Task 4 组件（全局 / 模块 / 页面私有，含 Props/Emits/Slots）— 参考 `.agents/templates/component-template.md`
Task 5 页面（结构 / 状态 / 生命周期 / loading-empty-error）— 参考 `.agents/templates/page-template.md`
```

### 8.3 文件设计（编码前必输出改动清单）

```text
新增文件：路径 + 作用 + 是否高风险
修改文件：路径 + 作用 + 是否需人工确认
不手改生成文件：src/types/、src/<路由配置>、src/<应用配置>、env/.env.project
页面登记：新增页面必须改 <路由配置源>（生成 src/<路由配置>，禁手改生成物）
```

---

## 9. 执行：编码规则

### 9.1 通用规则

```text
1. Vue3 + <script setup lang="ts">
2. 使用 <FRAMEWORK> 页面生命周期（页面生命周期/页面生命周期/页面生命周期/onUnload...）
3. 页面必须处理 loading / empty / error
4. 接口必须走 src/api（<HTTP_LIB>），禁止页面 原生请求
5. 复杂逻辑抽 src/hooks 或模块 hooks
6. 类型完整，禁无意义 any
7. 涉及跨端差异必须平台分支标注
8. 涉及核心业务必须提示人工复核
```

### 9.2 页面专属检查

```text
- 归属：主包 / 已有模块 / 新模块
- 新页面改 <路由配置源>，不手改 src/<路由配置>
- tabBar 页面用 uni.switchTab，不用 navigateTo
- 页面参数来自 页面生命周期 options；返回刷新放 页面生命周期
- 下拉刷新调用 uni.stopPullDownRefresh
- 长列表复用 z-paging 或 src/hooks/useZPaging.ts
- 禁直接使用 window / document / localStorage / wx.* / plus.*
```

### 9.3 组件专属检查

```text
- 层级：全局 src/components（命名优先 Ui*/Biz*）/ 模块 components / 页面私有
- Props / Emits / Slots 必须有类型
- 公共组件不直接请求接口、不直接跳业务路由
- 样式 scoped 或团队约定；不跨模块引用其他模块私有组件
- 导航栏优先 <UI_LIB> <NAVBAR>，禁止自造或引入其他第三方导航栏
```

### 9.4 API 专属检查

```text
- 页面不得直接 原生请求
- API 函数按业务模块放 src/api/
- 手写类型 src/typings，生成类型 src/types（pnpm openapi，不手改）
- 全局 request / token / 登录失效逻辑属高风险变更
- 支付 / 订单 / 钱包 / 优惠券 / 退款接口必须人工复核
```

### 9.5 接口字段变更联动

后端字段调整时，类型契约是驱动「全链路统一更新」的抓手，不靠记忆逐个改：

```text
1. 更新类型：生成类型跑 pnpm openapi（刷新 src/types）；手写类型改 src/typings
2. 跑 pnpm type-check：TS 编译器报出所有引用旧字段 / 旧类型的使用方
3. 顺报错修复：逐个修 hooks / 组件 / 页面，不遗漏、不绕过（不用 as any 掩盖）
4. 输出受影响清单：在 Changed Files / Impact Scope 列出所有联动修改的文件
5. 高风险接口（支付 / 订单 / 钱包 / 优惠券 / 登录）变更须人工复核
```

要点：

- `pnpm type-check` 是「字段统一更新」的验证闭环：改一处类型，所有用旧字段的地方必须编译报错并被修复。
- 字段名尽量全链路同名（类型 ↔ 接口 ↔ UI），减少映射；确需语义转换见 `.agents/rules/project-rules.md`「字段映射红线」。
- 禁止用 `as any` / 中间映射层来「消化」字段不一致，应让类型契约真正对齐。

---

## 10. 自检清单

```text
[ ] 完成输入分型 + 需求完整度评分（或说明可跳过）
[ ] 新页面是否登记 <路由配置源>，未手改 src/<路由配置>
[ ] 使用 <script setup lang="ts"> + <FRAMEWORK> 生命周期
[ ] 未绕过 <HTTP_LIB> / src/api 直接请求
[ ] 处理 loading / empty / error
[ ] 无无意义 any / as any
[ ] 无明显重复逻辑（否则抽 hooks / 组件）
[ ] 涉及视觉：已对齐 Pencil/Figma 设计稿（或标注缺设计）
[ ] 引入新库 / 不确定 API：已用 Context7 核查
[ ] 标注平台差异与高风险链路
[ ] 不影响登录 / 支付 / 权限 / 订单等核心链路（或已标人工复核）
[ ] 已使用 code-review 技能对本次变更自审（Security/Performance/Correctness/Maintainability/Testing），[CRITICAL]/[MAJOR] 问题已处理或纳入 Human Review Focus
[ ] 本次若引入新目录 / 新约定 / 新依赖 / 新全局模式：已同步更新对应 rules / AGENTS.md / CLAUDE.md，避免规范滞后于代码
```

---

## 11. 测试建议

```text
单元测试：API 参数构造、hooks 状态变化、工具函数
组件测试：loading / empty / error / 点击 / emit
页面测试：正常加载 / 接口失败 / 无数据 / 下拉刷新 / 上拉加载 / 返回刷新
平台测试：H5 / 微信小程序 / Android App / iOS App（按目标平台）
```

提交前至少运行 `pnpm lint` 与 `pnpm type-check`。

---

## 12. PR 描述模板

```md
## 背景
## 改动内容（新增/修改的页面、接口、组件、逻辑）
## 影响范围（页面 / 接口 / 平台 / 高风险链路）
## 测试情况
- [ ] H5  - [ ] 微信小程序  - [ ] Android App  - [ ] iOS App
## 风险点
## 回滚方案
## AI 使用说明（是否用 AI / 使用场景 / 是否人工确认）
```

---

## 13. Definition of Done

```text
[ ] 完成输入分型，按六阶段推进（或说明小任务合并原因）
[ ] 需求点全部覆盖，清单完整（页面/接口/状态/组件/埋点/多端）
[ ] 涉及视觉已对齐设计稿，引入新库已核查文档
[ ] 页面状态完整，接口封装规范，类型完整
[ ] 无无意义 any、无明显重复、无页面直写 request
[ ] 无明显跨端风险，高风险链路已标人工复核
[ ] PR 描述完整，自测 + AI Review 完成
[ ] 已使用 code-review 技能完成本次变更自审，审查结论纳入 Human Review Focus
```

---

## 14. 强制约束（技术栈对齐）

```text
对齐：<HTTP_LIB>(src/http) + src/api、src/hooks、src/store(<STORE_LAYER>)、
      src/typings(+src/types 自动生成)、主包+模块、config/projects、<UI_LIB>
禁止：src/composables、src/stores、自封装 request.ts、页面 原生请求
不手改生成文件：src/types/、src/<路由配置>、src/<应用配置>、env/.env.project
```

---

## 15. 高风险规则

涉及以下链路必须在「待确认问题」与「多端风险」显式标注，并提示人工复核：

```text
登录 / 注册 / 认证 / 权限
支付 / 订单 / 退款 / 钱包 / 优惠券
上传 / 定位 / 推送
全局 request(alova.ts) / token / storage(<STORE_LAYER>)
全局 store / 公共组件 / 路由拦截(interceptor.ts)
config/projects/* / 环境配置 / 构建脚本 / <路由配置源> / <应用配置源>
```

---

## 16. 禁止事项

```text
1. 未分析需求 / 未对齐设计直接写代码
2. 未说明文件结构直接生成多文件改动
3. 新增页面未提示改 <路由配置源>，或直接手改 src/<路由配置>
4. 页面直接 原生请求，未走 <HTTP_LIB> + src/api
5. 忽略 loading / empty / error / 平台差异
6. 对 .pen 设计文件使用 Read/Grep（必须走 Pencil MCP）
7. 凭记忆断言库 API（应 Context7 核查）
8. 直接修改生产配置 / 对核心业务大规模不可控重构
9. 未经说明修改公共组件 / 全局 request / store / 路由配置
10. 引入 .zcf/plan、.claude/plan 作为项目规范产物
11. 把「每步强制确认」作为本项目立场（与 `workflow-orchestration-skill.md §7` 冲突）；本项目统一用「分级确认门禁」，详见 §4 各阶段 `⛔ 必停` 点与 §4 末尾总述
```
