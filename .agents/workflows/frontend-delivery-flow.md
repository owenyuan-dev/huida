# `.agents/workflows/frontend-delivery-flow.md`

# 前端开发全流程 × Skills 配合指南

> 把团队 7 步前端交付流程与 `.agents` skills 精确对齐。**查「这步敲哪个命令」看 §1，查输入输出/操作看 §2，查缺口与易混边界看 §3，查 vitest 规范看 §4。**
>
> 非命令入口：本文档不定义 `dev-*`，执行仍走各 `dev-*` adapter → workflow / core skill。读者：前端开发、前端经理、AI。映射权威：`skills/README.md` 路由表。
>
> AI 约束：不启 dev server / 不跑真机（`no-dev-debug`）；冒烟验证用项目 vitest 自动化承担（§4），UI 审查前端用 `ui-verification-skill` 配合；业务决策、发布按键归人。

---

## 1. 速览：一步一命令

```text
①需求 → ②领取 → ③开发 → ④提测 → ⑤冒烟+UI → ⑥修 Bug → ⑦上线 → ⑦'复盘
```

| 步 | 主命令 | 产出 |
|----|--------|------|
| ① 需求评审与拆分 | `/dev-pre-development-review` · `/dev-requirement-breakdown` | 迭代文件夹 00-05 + Jira 子任务 + 工时 |
| ② 领取任务 | `/dev-jira-task`（Jira 状态操作）+ 建分支 | 主/子任务切「处理中」+ 分支 `feature/vx.y/SAAS-XXXX-NN-desc` |
| ③ 开发 | `/dev-development` · `/dev-code-review` | 代码 + vitest + CR 报告 |
| ④ 提测 | `/dev-pre-test-check` → `git-test-reset` → `/dev-jira-submit-test` | Go 判定 + test 分支 reset + 提测说明 + Jira 转「提测」 |
| ⑤ 冒烟验证 + UI 审查 | vitest（§4）· `ui-verification` · `testing`（回归清单） | 自动化验证通过 + UI/回归清单 / Bug 转 ⑥ |
| ⑥ 修复 Bug | `/dev-bugfix` | 修复 + 回归 + 重新提测 |
| ⑦ 验收与上线 | `/dev-release` | 分端 Go/Kill + 发布 + 上架合规 |
| ⑦' 复盘 | `/dev-post-development-retrospective` | 复盘报告 + 反哺 DoR/DoD |

> AI 介入度（详见 §2 各步标记）：**高** = 主力执行（编码 / 评审 / 拆分）· **中** = 辅助检查与判定 · **低** = 人工为主。

---

## 2. 逐步详解

> 每步给：**敲**（命令链）· **入→出**（输入→产出）· **做**（操作要点 + AI 边界）。缺口与易混边界集中在 §3，此处不重复。

### ① 需求评审与任务拆分　`[AI:高]`
- **敲**：`/dev-pre-development-review`（DoR 评审）→ `/dev-requirement-breakdown`（拆 Jira 子任务 + 工时）
- **入→出**：PRD/需求文档 + 仓库 → 迭代文件夹（`00 摘要` / `01 文档评审` / `02 任务拆分` / `03 工时` / `04 风险` / `05 多端上架`）+ Jira 子任务 `local/SAAS-XXXX_tasks.json`
- **做**：完整性 <7 分 AI 主动追问，别跳过；工时按 §3.3 双口径分流。负责人：产品 + 前端。

### ② 领取任务　`[AI:中]`
- **敲**：`/dev-jira-task`（WIP 检查 → `start` 切处理中：子任务+主任务一起流转）+ 建分支 `feature/vx.y/SAAS-XXXX-NN-desc`。命令链与通道约定见 `jira-ops.md`。
- **准入**：任务选择/经办人指派是人力决策；`dev-delivery-lifecycle` Phase 4 前置门禁校验「子任务 Done / 分支合规 / commit 带任务号」，不过禁编码。详见 §3.1。

### ③ 开发（代码 + vitest + CR）　`[AI:高]`
- **敲**：`/dev-development`（编码：UI 先行 → Mock → 接口）→ 补 vitest（规范见 §4）→ `/dev-code-review`（强制自审）
- **入→出**：Jira 子任务 + 设计稿（`design-analysis` 预拆 UI 清单）→ 代码 + `src/__tests__/*.spec.ts` + CR 报告（CRITICAL/MAJOR/MINOR/NIT）
- **做**：跑 `self_test_checklist` 7 维自测；高风险链路写码前读 `security-skill`；CRITICAL 清零才进 ④。AI 不替人判断业务正确性。

### ④ 提测　`[AI:中]`
- **敲**：`/dev-pre-test-check`（gate：Go / Conditional Go / Hold / No-Go，**本 gate 无 Kill**）→ Go 后 `git-test-reset`（reset test 分支，`--force-with-lease`）→ `/dev-jira-submit-test`（`selftest-report` 自测报告 → `submit-test --dry-run` 预演 → 正式流转 Jira 转「提测」+ 群通知文案）
- **入→出**：迭代文件夹 02+04 + 自测报告 → 提测检查报告 + Go 判定 + test reset 记录 + 提测说明（环境/账号/回归点）+ Jira 状态「提测」
- **做**：gate 管质量、`git-test-reset` 管 git 操作、`dev-jira-submit-test` 管 Jira 状态流转，三段分离别混（§3.3）；AI 辅助判定不替测试负责人决策。

### ⑤ 冒烟验证 + UI 审查　`[AI:中]`
- **敲**：跑 vitest 自动化验证（§4）· `ui-verification-skill` 出 UI 问题清单（对照 `design-analysis` ③ 产出的 UI 基线）· `testing-skill` 出回归清单 · `env-debug-skill` 定位环境/账号问题；Bug 转 `/dev-bugfix`
- **入→出**：test 包（④ 已 reset）+ 设计稿/UI 清单 → vitest 通过 + UI 问题清单 + 回归清单 / Bug 转 ⑥
- **做**：用项目 vitest 代替手工冒烟的**可自动化部分**（逻辑/状态/契约）；**前端自己用 `ui-verification` 配合 UI 审查**（设计师最终验收，前端不甩手）；配合测试定位环境/账号/数据问题。**AI 跑不了端到端主流程冒烟**（打开→登录→下单→支付），仍归测试真机。

### ⑥ 修复 Bug　`[AI:高]`
- **敲**：`/dev-bugfix`（内部强制读 review+testing）→ `review` + `code-review` 复核 → 补回归 vitest → `git-test-reset` 重新提测
- **入→出**：Bug 描述 + 复现 + 报错 + 代码路径 → 修复 + 回归清单 + 重新提测记录
- **做**：修完必须复核 + 回归，不能直转测。

### ⑦ 验收与上线　`[AI:中]`
- **敲**：`/dev-release`（端到端：`release-skill` 发布检查 → `pre-release-review` 上线 gate **分端 Go/Hold/No-Go/Kill** → 商店类串 `/dev-app-review`（uni-app flavor）→ `git-release-merge` 生产合并）
- **入→出**：迭代文件夹 05 + 提测报告 + Bug 修复记录 + 上架材料（证书/版本号/隐私协议）→ 发布报告 + 分端 Go/Kill + 上架合规 + 生产合并
- **做**：商店类（App/小程序/鸿蒙）必走 `app-review`，H5 跳过；gate 给 Kill 必须回炉；只做单段 gate 用 `/dev-pre-release-review`。AI 不替发布负责人按发布键、不填真实资质。负责人：前端经理 + 产品（验收）/ 前端（发布）。

### ⑦' 复盘　`[AI:中]`
- **敲**：`/dev-post-development-retrospective`
- **入→出**：迭代文件夹 02+03+04 + 实际 git log/PR + 测试结果 → 复盘报告（偏差量化 / 5why / Keep-Stop-Start / 改进 backlog）+ 反哺 DoR/DoD
- **做**：每迭代一次；结论团队确认才定稿（draft→reviewed→finalized）；反哺项落下迭代 gate。AI 不替团队定改进优先级。

---

## 3. 缺口与易混边界

### 3.1 ②领取任务 —— 决策归人，操作归 AI
任务选择/经办人指派仍是**人力动作**（对齐 `no-dev-debug`）；状态操作层已由 `/dev-jira-task` 承接（WIP 检查、`start` 切处理中、每日工时、阻塞暂停，通道约定见 `jira-ops.md`）。lifecycle Phase 4 前置门禁（§2②）不变。

### 3.2 ⑤冒烟 —— vitest 代替手工验证 + 前端配合 UI 审查
冒烟的**可自动化验证**（逻辑/状态/契约）用项目 vitest 承担（§4），减少手工依赖；**UI 审查前端自己用 `ui-verification-skill` 配合**（出视觉问题清单），设计师做最终验收——前端参与不甩手。⑤ 的 AI 配合 skill 组合（`testing` / `ui-verification` / `design-analysis` / `env-debug` / `dev-bugfix`）见 §2⑤。

### 3.3 易混 skill 边界速查

| 场景 | 易混 | 切分 |
|------|------|------|
| 提测 | `pre-test-check` / `git-test-reset` / `dev-jira-submit-test` | gate（质量判定）vs git 操作（reset test）vs Jira 状态流转（`submit-test` dry-run 先行）。先判 Go → 再 reset → 最后流转 |
| 上线 | `pre-release-review` / `release-skill` / `git-release-merge` / `app-review` / `dev-release` | gate 判定 / 发布检查 / 生产合并 / 上架合规 / 端到端编排。`dev-release` 已自动编排前四者 |
| 复盘 | `post-retrospective` / `scheduled-audit` | 人工深度归因（每迭代）vs 自动周期度量（正交） |
| 审查 | `review-skill` / `code-review-skill` | 项目守门（给 Merge Suggestion）vs 通用放大（给 findings）。**PR Review 两步组合**：`/dev-pr-review` → `code-review` |
| 工时 | `estimation_standards` / pre-dev 区间法 | 条目级（拆任务填，AI 系数 0.5-0.95）vs 迭代级（DoR 估，±50% + 四端系数）。分流：拆子任务用前者，估迭代总量用后者 |
| 需求 | `pre-development-review` / `dev-delivery-lifecycle` | DoR 门禁（能否开始）vs 操作流程（怎么做）。PRD 评审优先 gate，Jira 交付优先 lifecycle；pre-dev 产基线 → lifecycle P3 建 Jira，不重复评审 |
| Jira 操作 | `dev-jira-*` / `dev-requirement-breakdown` / `dev-delivery-lifecycle` | 状态流转/工时/报告操作层 vs 建单拆分与交付编排方法论。拆分产物落库二选一，不重复走两套（详见 `jira-ops.md` §4） |

---

## 4. 自动化测试用例规范（配合 `testing-skill`；以项目实际测试框架为准，示例为 Vitest）

未配置测试框架的项目，⑤ 的自动化验证退化为 `pnpm lint` + `pnpm type-check` + 自测 Checklist；已配置 Vitest 的按下述规范执行（门禁是否串 lint-staged 按项目实际）。**承担 ⑤ 冒烟阶段的自动化验证**（代替手工回归的可自动化部分），提测前 `pre-test-check` 也会核自测覆盖度。

**必写红线**（改动即补，CRITICAL=0 才提测）：
- **认证**：token 过期判定、登录注册分支、权限校验
- **交易**：订单状态机、退款、钱包、优惠券计算
- **全局**：request 拦截、store mutation、领域关键纯函数（如邀请/口令解析、日期解析）
- **纯函数**：`src/utils/` 工具

**落地**：
- 位置 `src/__tests__/*.spec.ts`；命令 `pnpm test`(= `vitest run`) / `test:watch` / `test:coverage`
- 起步：`src/utils` 纯函数 → hook 纯逻辑 → 组件 Props/Emits
- **建议写**：复用 hook 纯计算分支、组件 emit 契约
- **可缓**：UI/样式/强依赖真机交互（靠 `self_test_checklist` 手工 + 真机）
- 门禁：已串入 lint-staged（提交 `src/**/*.{ts,vue}` 改动时自动跑 `pnpm test`），提测前仍建议全量跑一次

> **何时跑、跑多少按分级**（权威定义 `.agents/hooks/validation-checklist.md`「分级校验策略」）：开发/修 Bug 改码循环内不跑 CLI 校验（L0）；任务收尾只跑增量（L1）；全量校验收敛到提测/审查/上线等 L2b 节点。任务计划产物一律落 `.agents/plans/active/`（分档见 `development.md` §4.3）。

> 示例：
> ```ts
> // src/__tests__/dateUtil.spec.ts
> import { describe, it, expect } from 'vitest'
> import { parseDateSafe } from '@/utils/dateUtil'
>
> describe('parseDateSafe', () => {
>   it('中式日期字符串转 ISO', () => { /* ... */ })
>   it('超精度时间戳截断', () => { /* ... */ })
> })
> ```

---

## 5. 附录：命令速查表（16 个 `dev-*` × 流程环节）

| 命令 | 定位 | 主要环节 |
|------|------|---------|
| `/dev-pre-development-review` | DoR 开发前评审 gate | ① |
| `/dev-requirement-breakdown` | Jira 需求拆子任务 + 工时 | ① |
| `/dev-delivery-lifecycle` | 6 阶段交付编排（①③ 的方法论总调度；②领取与④提测流转由 `dev-jira-*` 承接） | ①③ |
| `/dev-development` | 编码主流程 | ③ |
| `/dev-code-review` | 代码强制自审（→ code-review-skill） | ③④⑥ |
| `/dev-ponytail` | 极简编码哲学（可叠加） | ③ |
| `/dev-pr-review` | PR Review 守门 workflow | ③④⑦ |
| `/dev-pre-test-check` | 提测前 DoD gate | ④ |
| `/dev-jira-submit-test` | Jira 提测状态流转（dry-run 先行） | ④⑥ |
| `/dev-bugfix` | Bug 修复 workflow | ⑥ |
| `/dev-refactor` | 重构 workflow | ③（重构场景） |
| `/dev-release` | 发布端到端编排（含上线 gate） | ⑦ |
| `/dev-pre-release-review` | 上线前 DoD gate（单段入口） | ⑦ |
| `/dev-app-review` | 上架合规审查（商店类） | ⑦ |
| `/dev-post-development-retrospective` | 迭代复盘 + 反哺 DoR/DoD | ⑦' |
| `/dev-jira-task` | Jira 领取/工时/暂停操作 | ②③（每日） |

---

> **维护**：随 skill 体系演进同步。新增/拆分 `dev-*` 或 gate skill 时，更新 §1 速览 + §5 表；核心路由单一事实源仍为 `.agents/skills/README.md`。
