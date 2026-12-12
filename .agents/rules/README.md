# AI Rules Index

> Rules 是项目内持久化的“判断依据”：约定什么是正确边界、哪些做法禁止、代码应该放在哪里、哪些链路必须人工复核。
> 本目录只保存原则和红线；执行步骤、示例代码、检查清单放在 `.agents/skills/`；任务推进顺序放在 `.agents/workflows/`；单次需求变更放在 `.agents/sdd/`。

## 为什么需要 Rules

AI 编码最容易失控的点不是语法，而是项目边界：按通用习惯新建目录、绕过既有请求层、忽略多端差异、误改生成文件，或者把高风险链路当普通改动处理。

Rules 用来解决这些问题：

- 统一边界：让 AI 在命名、目录、接口、状态、平台差异、高风险链路上有明确依据。
- 按需加载：只在需要确认某类规范时读取对应规则，避免一次性塞入整本文档。
- 降低漂移：把长期稳定的“做什么 / 不做什么”沉淀在项目里，不依赖单轮对话记忆。
- 提高接纳率：生成或审查结果更贴合本项目的 Vue3 + TypeScript + <FRAMEWORK> + <HTTP_LIB> + Pinia + <UI_LIB> 技术栈。

## Rules / Skills / Workflows 边界

| 类型 | 回答的问题 | 本项目位置 | 内容边界 |
| --- | --- | --- | --- |
| Rules | 是什么、不能是什么 | `.agents/rules/` | 原则、红线、目录边界、契约、风险判定 |
| Skills | 怎么做、先做什么再做什么 | `.agents/skills/` | 分场景实施方法、示例、检查清单、输出模板 |
| Workflows | 当前任务如何推进 | `.agents/workflows/` | 需求分析、开发、BugFix、Review、发布等流程 |
| Docs | 权威工程规范 | `docs/guide/`、`CLAUDE.md`、`AGENTS.md` | 面向团队的完整规范和背景说明 |
| SDD | 单次需求变更事实源 | `.agents/sdd/` | proposal、tasks、spec delta、设计记录 |

判断方式：

- 一句话能说明，且是长期约束：放 Rules。
- 需要步骤、示例、模板、检查清单：放 Skills。
- 描述一次任务从开始到交付的顺序：放 Workflows。
- 描述完整工程背景、历史原因、团队规范：放 `docs/guide/` 或根级文档。

## 本项目 Rules 清单

本项目不照搬通用 `01-项目概述` 到 `11-测试规范` 的大而全拆法。原因是这些细分内容已经分别由 `docs/guide/` 和 core skills 承担；Rules 只保留 AI 最容易违反、且需要快速判断的项目红线。

| 文件 | 何时读取 | 主要解决的问题 |
| --- | --- | --- |
| `project-rules.md` | 开始任何编码、Review、发布任务前 | 技术栈、目录边界、基础编码约束、AI 输出字段 |
| `generated-files-rules.md` | 涉及页面、manifest、OpenAPI、环境配置时 | 禁止手改生成文件，明确应改源配置或脚本入口 |
| `platform-rules.md` | 涉及多端、平台分支、平台 API、nativeBridge 时 | 收敛平台差异，避免 `wx.*` / `plus.*` / `window.*` 散落 |
| `high-risk-rules.md` | 涉及登录、支付、订单、钱包、优惠券、权限、全局链路时 | 标记 High Risk，强制输出验证和人工复核重点 |
| `git-commit-rules.md` | 生成 / 审查 commit message、提交前 | type 白名单（禁复合 type）、scope 推荐、husky 拦截机制 |
| `../hooks/high-risk-files.md` | 命中高风险文件路径时（请求层 / 权限码 / 守卫 / 持久化 / 构建配置等） | 高风险文件清单与输出要求（PostToolUse 门禁依据） |

## 按任务加载建议

| 任务类型 | 必读 Rules | 继续读取 |
| --- | --- | --- |
| 新功能 / PRD | `project-rules.md` | 涉及页面配置读 `generated-files-rules.md`；涉及平台能力读 `platform-rules.md`；涉及高风险业务读 `high-risk-rules.md` |
| 新页面 | `project-rules.md`、`generated-files-rules.md` | 有分享、扫码、支付、上传、定位时读 `platform-rules.md` / `high-risk-rules.md` |
| 新组件 | `project-rules.md` | 公共组件或跨端表现复杂时读 `platform-rules.md` / `high-risk-rules.md` |
| API 接入 | `project-rules.md` | 涉及登录、支付、订单、钱包、优惠券时读 `high-risk-rules.md` |
| BugFix | `project-rules.md` | 按影响面补充生成文件、多端、高风险规则 |
| 重构 | `project-rules.md` | 触碰全局 request、store、公共组件、adapter 时读 `high-risk-rules.md` |
| PR Review | `project-rules.md` | 按 diff 命中范围补充其余 rules |
| 发布 | `project-rules.md`、`generated-files-rules.md`、`platform-rules.md`、`high-risk-rules.md` | 同步读取 release / testing / git-mr / monitoring skills |

## 与本项目技术栈的硬边界

- 请求层：使用 <HTTP_LIB>，入口为 `<HTTP_LAYER>` + `src/api/*.ts`。
- 状态层：使用 `src/store/`（约 15 个 store），持久化关注 `src/store/<STORE_LAYER>.ts`。
- 类型：手写类型放 `src/typings/` 或模块内 `types.ts`；`src/types/` 为自动生成。
- 页面：主包在 `src/pages/`；模块在 `src/<MODULES>/*/pages/`（7 个模块：<BUSINESS_DOMAINS>/<BUSINESS_DOMAINS>/<BUSINESS_DOMAINS>/<BUSINESS_DOMAINS>/<BUSINESS_DOMAINS>/<BUSINESS_DOMAINS>/<BUSINESS_DOMAINS>，单一事实源 `config/sub-packages.ts`；<BUSINESS_DOMAINS> 为共享静态资源模块，不可裁剪）。
- 样式与 UI：优先 <UI_LIB>（**导航栏必须 `<NAVBAR>`**）、<CSS_SOLUTION>、项目主题变量；**禁硬编码颜色**（`#fff`/`#333`/`#666`/`#999`/`#f8f8f8`），用 `$ui-*` 别名或 `var(--color-*)`（封闭色板见 `src/style/_theme.scss`）。
- Schema 渲染：`src/schema/` 配置驱动（blockRegistry + codegen 覆盖页 `index.<project>.vue`，禁手改）；mp 禁 `<component :is>` 用静态 v-if。
- 埋点：`src/services/track/`（原 `cls/` 已迁移），接口 `/api/dw/eventBatch`。
- 多项目：配置源在 `config/projects/{saas,qianyueji}/`（目录化），不要把租户差异写死到页面。
- 禁止通用 VAF 残留：不要新建 `src/composables`、`src/stores`、自封装 `request.ts`，页面不要直写 `原生请求`。

## 维护原则

1. Rules 只放原则和红线，不复制 `docs/guide` 全文。
2. 与代码冲突时，以代码为准，并反馈修订规则或权威文档。
3. 新增规则文件前先确认是否已有 skill 或 guide 承担，避免重复事实源。
4. 高风险规则必须进入最终输出的 `Human Review Focus`。
5. Rules 不替代 `pnpm lint`、`pnpm type-check`、CI 和人工 Review。

## 优化建议

建议后续保持“四类规则 + 多个 Skills”的结构，不回退到 01-11 大拆分。当前更值得补强的是：

- 在 `.agents/hooks/` 中把生成文件、高风险文件、平台 API 直写做成提示型门禁，并逐步从提示升级到阻断。
- 在 core skills 中继续承载详细步骤，例如 API 接入、页面开发、组件拆分、平台适配，而不是把示例塞回 Rules。
- 在 `.agents/project/` 维护业务词汇、模块索引、状态/API 标准，让 Rules 只引用稳定结论。
- 每次高风险事故或 Review 高频问题出现后，只把“长期红线”沉淀进 Rules，把“操作步骤”沉淀进对应 Skill。
