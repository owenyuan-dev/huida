# Project Rules

> 来源：`AGENTS.md`、`CLAUDE.md`、`docs/guide/README.md`
> 本文件是 shared 层通用版（技术栈用占位符）。接入后按 [CHECKLIST](../../CHECKLIST.md) 填占位符；具体技术栈约束由所选 flavor 注入。

## 技术栈

- Vue 3 + TypeScript + `<FRAMEWORK>`。
- 请求层使用 `<HTTP_LIB>`：`<HTTP_LAYER>` + `src/api/*.ts`。
- 状态层使用 Pinia：`src/store/`，持久化关注 `src/store/<STORE_LAYER>.ts`。
- UI 使用 `<UI_LIB>`、`<CSS_SOLUTION>`、项目主题变量。
- 多项目配置位于 `config/projects/<PROJECT_NAMES>/`（目录化：`index.ts` + `app.ts` + `assets/` + `schemas/`），环境文件位于 `env/`。

## 目录边界

- 主代码页面放 `src/pages/`（uni-app flavor 主包；admin flavor 用 `src/views/`）。
- 模块/分包页面放 `src/<MODULES>/*/pages/`。
- 页面私有组件、hooks、types 优先放页面目录内。
- 模块复用组件、hooks、utils 放对应模块目录。
- 跨业务稳定复用才上升到 `src/components/`、`src/hooks/`、`src/utils/`。
- API 定义放 `src/api/`，请求实例和拦截器放 `<HTTP_LAYER>`（通常 `src/http/`）。
- 业务流程编排放 `src/services/`，不要把复杂跨平台流程堆在页面里。

## 编码约束

- 使用 TypeScript 明确契约，不用 `any` / `as any` 掩盖类型问题。
- 组合式函数使用 `useXxx.ts`。
- Vue 单文件组件和目录入口倾向 `PascalCase/index.vue`。
- 手写类型放 `src/typings/`，自动生成类型保留在 `src/types/`。
- 新代码使用 Vue3 Composition API 和 `<script setup lang="ts">`。
- 第三方工具库（lodash、crypto-es 等支持路径导入的库）使用**路径导入**而非解构导入：`import debounce from 'lodash/debounce'` ✓ / `import { debounce } from 'lodash'` ✗。仅打包用到的单个模块文件，减少产物体积。
- 提交前至少说明 `pnpm lint` 和 `pnpm type-check` 的执行情况。
- commit message 遵循 conventional commits（**单一 type** + 可选 scope），禁 `refactor & fix` 复合写法；完整规则见 `git-commit-rules.md`，husky `commit-msg` 会拦截不合规提交。
- **修改或新增代码后，必须使用 `code-review` 技能**（`.agents/skills/core/code-review-skill.md`）对本次变更进行自审，覆盖 Security / Performance / Correctness / Maintainability / Testing 五大维度；审查结论（含 `[CRITICAL]` / `[MAJOR]` 级别问题）须纳入最终输出的 `Human Review Focus`。纯文档 / 注释 / 配置文案修改可豁免。

## 字段映射红线

类型契约（`src/typings` / `src/types`）是字段单一事实源。UI 字段名 = 接口返回字段名 = 类型定义字段名，三者同名，避免在视图层做无意义重命名。

判定标准看映射右侧：

| 类型 | 示例 | 判定 |
| --- | --- | --- |
| 纯重命名（右侧 = 裸字段引用） | `{ name: data.userName }`、`{ id: row.goodsId }` | 禁止 |
| 语义转换（右侧 = 表达式 / 函数 / 映射表） | `{ timeText: formatTime(data.createTime) }`、`{ yuan: data.fen / 100 }`、`{ text: STATUS_MAP[data.status] }` | 允许，须注释 |

规则：

- 组件 Props 字段名优先对齐数据源类型，父组件不做无意义改名后下传。
- 接口字段调整时，改 `src/typings` / `src/types` 后必须跑 `pnpm type-check`，顺编译报错修复全部使用方（hooks / 组件 / 页面），不靠记忆。
- 字段全链路对齐做法见 `.agents/skills/core/api-skill.md`；映射检测 hook 见 `.agents/hooks/validation-checklist.md`。

## ID 类型约束

所有含 `id` 的字段（`userId` / `orderId` / `goodsId` / `skuId` 等）在 API 请求参数和响应类型中**强制声明为 `string`**，即使后端返回数字格式。

**理由**：JS `number` 仅安全表示 53 位整数（`Number.MAX_SAFE_INTEGER`），雪花算法 / 大数字 ID 走 `number` 会丢精度（`JSON.parse` 自动转 number 时末几位归零）。前端统一 `string` 规避。

**落地**：

- `src/typings` 手写类型：id 字段一律 `string`。
- `src/types` OpenAPI 生成类型：若后端 schema 标 `number`，需在请求/响应层 `String(id)` 转换（生成配置或拦截器统一处理），不在业务代码逐处转。
- 路径 / 查询参数：`` <HTTP_CALLER>`/goods/${id}` `` 的 `id` 形参类型 `string`，示例见 `.agents/skills/core/api-skill.md`。

判定：字段名含 `id`（不区分大小写）且原类型为 `number` → 必须改 `string`。

## AI 任务产物路径红线（2026-10-27 起）

**无论从哪个入口启动任务（项目 `dev-*` 命令、或 `/workflow` 等用户全局 / 工具自带 skill），AI 任务产物路径一律以本项目 `.agents/` 体系为准，工具 skill 自带的产物路径一律被本项目规则覆盖：**

| 产物 | 项目规定路径 | 被覆盖的工具默认路径 |
| --- | --- | --- |
| 任务计划 / 迭代文档 | `.agents/plans/active/<scope>/`（完成后归档 `.agents/plans/archive/<scope>/`） | `.zcf/plan/current/`、`.claude/plan` 等 |
| 记忆沉淀 | `.agents/memory/`（索引 `MEMORY.md`） | `~/.claude/...` 私有路径 |
| SDD 变更 | `.agents/sdd/changes/<change-id>/` | — |
| 复盘 | `.agents/plans/retrospectives/` | — |

判定：任务计划写入了 `.zcf/` / `.claude/plan` / 其他工具私有目录 → 违规，改写 `.agents/plans/active/`。（实战教训：某项目曾一个月内 44 个计划散落 `.zcf/`、规范路径零增长——弱触发「需可追踪时」不可靠，故设红线 + 分档硬规则〔`development.md` §4.3〕。）

## 禁止事项

- 目录命名以 `.agents/project/folder-structure.md` 登记为准，全项目统一勿混用：uni 场景惯例 `src/hooks` + `src/store`（禁 VAF 残留 `src/composables` / `src/stores`）；admin 场景按项目实际登记（常见 `src/hooks` + `src/stores/modules`）。
- 禁止自封装 `request.ts` 绕过 `<HTTP_LAYER>`。
- 禁止页面、组件、hooks 直接使用原生请求 API（`uni.request` / `fetch` / `axios` 等）绕过 `<HTTP_LIB>`。
- 禁止页面、组件、hooks 直接调用平台原生剪贴板 API（如 `uni.setClipboardData` / `navigator.clipboard.writeText`）实现复制功能；**必须使用项目统一的剪贴板 hook**（内部统一处理空值校验、错误提示、微信小程序平台分支隔离（避免双 toast 冲突）和防重复点击状态）。例外：SDK 底层工具类或「清除剪贴板」等非复制语义场景可豁免。
- 禁止在视图层做无意义字段重命名映射（如 `{ name: data.userName }`）；语义转换（时间格式化 / 单位换算 / 枚举映射）允许并须注释，详见上方「字段映射红线」。
- 禁止把单页面状态、弹窗显隐、表单临时值提升到全局 store。
- 禁止把租户/项目差异硬编码进页面或组件，优先走 `config/projects/*` 或运行时配置。
- 禁止导航栏不用项目统一的 `<NAVBAR>` 组件（禁自定义 / 第三方导航栏）。
- 禁止硬编码颜色（`#fff`/`#333`/`#666`/`#999`/`#f8f8f8`），用主题 token 别名（如 `$ui-*`）或 CSS 变量（如 `var(--color-*)`，封闭色板见 `src/style/_theme.scss`，若装 theme-color-system 增强）。
- 禁止把任务计划 / 迭代文档写入 `.zcf/plan`、`.claude/plan` 等工具私有路径（见「AI 任务产物路径红线」），一律落 `.agents/plans/active/`。

## AI 输出要求

AI 完成任务时必须输出：

```md
## Summary
## Changed Files
## Platform Risks
## Tests / Validation
## Human Review Focus
```
