---
applicable_flavors: [<FRAMEWORK>, admin-naive]
---
# Project Bootstrap Skill（接入分析 · AI 自动化）

> 接入模板后**首次执行**：AI 自动分析目标项目 → 生成 `.agents/project/*` + 填占位符 + 校验流程。
> 把「手动梳理项目内容」升级为「AI 分析 + 生成草稿 + 人工确认」，让 dev-* 工作流立即理解项目。

## §1 目标

接入新项目时，自动建立 AI 对项目的理解：扫描技术栈 / 目录 / 业务 → 生成项目事实源（`.agents/project/`）→ 填占位符 → 校验 adapter。产出接入报告 + 待人工确认项。

## §2 触发时机

- 接入模板（`init-template.mjs` + `pnpm ai:setup-adapters`）后**首次**。
- 项目重大重构后（技术栈 / 目录 / 业务域变化）重新跑。
- 触发词：「分析本项目」「初始化项目上下文」「project-bootstrap」。

## §3 分析流程

### 3.1 跑分析脚本（推荐，精准快速）

```bash
node scripts/scan-project.mjs          # 输出 JSON
```

脚本输出（AI 消费）：
- `flavor`：识别到的场景（<FRAMEWORK> / admin-naive）
- `techStack`：httpLib / uiLib / storeLayer / routing / css
- `placeholders`：直接可填的占位符映射（`<HTTP_LIB>` → 实际值）
- `dirStructure.srcTop`：src/ 一级目录
- `businessDomains`：推断的业务模块（来自 <MODULES> / views / pages / api）
- `genFiles`：识别到的生成文件
- `hints`：需人工确认的项（识别失败的）

### 3.2 AI 补充分析（脚本不覆盖的）

- 读项目根 `README.md` / `CLAUDE.md`（若有）→ 项目定位 / 业务背景。
- 读 `src/typings/` 业务类型 → 提炼业务术语（实体名 / 枚举 / 核心概念）。
- 读 `src/api/` 接口文件名 + 注释 → 补充业务域。
- 扫 `src/store/` → 状态层实际用法（持久化 key / 模块划分）。

## §4 生成产物

基于 §3 分析，生成 / 重写 `.agents/project/`（参考骨架：`shared/project/*.md`）：

| 文件 | 生成内容（AI 草稿） |
|------|-------------------|
| `project-overview.md` | 项目定位（从 README）+ 技术栈（从 scan.techStack）+ 核心模块（businessDomains）+ 核心链路（从 api/store 推断） |
| `folder-structure.md` | 目录结构（scan.dirStructure）+ 模块划分（businessDomains）+ 生成文件（genFiles） |
| `business-glossary.md` | 业务术语草稿（从 typings / api / 模块名）+ 高风险业务词（pay/order/wallet 等，标「待确认」） |
| `api-standard.md` | 请求层方案（httpLib / HTTP_LAYER / HTTP_CALLER）+ 接口组织（api/ 文件） |
| `state-standard.md` | 状态层（storeLayer）+ 持久化（从 store 实际用法） |
| `ui-standard.md` | UI 库（uiLib）+ 样式方案（css）+ 组件约定 |
| `platform-differences.md` | 仅 <FRAMEWORK>：多端矩阵（从 platforms） |
| `release-standard.md` | 仅多项目：构建命令（从 scripts） |

### 调整 .agents/rules/（★ 同样重要，草稿 + 人工确认）

`.agents/project/` 是「项目是什么样」（事实），`.agents/rules/` 是「AI 必须守的边界」（红线）。两者都要按项目分析调整。rules 是 AI 编码时强制读取的，比 project 更敏感——AI 给草稿，**业务判断必须人工确认**。

根据 scan + §3.2 分析调整（4 个 rules 文件）：

| rules 文件 | 调整内容 | 来源 |
|-----------|---------|------|
| `generated-files-rules.md` | `<GEN_FILES>` 填 scan.genFiles 实际清单；「正确入口」表对齐项目脚本 | scan.genFiles |
| `high-risk-rules.md` | 从 `src/api` + `src/store` 分析业务高风险链路（auth/pay/order/permission/group 等），补入清单 | AI 分析 + **人工确认** |
| `git-commit-rules.md` | scope 白名单填 scan.businessDomains（你的业务模块名）；commit 正例改用你的模块 | scan.businessDomains |
| `platform-rules.md` | <FRAMEWORK>（多端）：被 uni flavor 版替换（保留）；**admin（单端）：本文件大部分不适用，改引用 `web-platform-rules.md` + `platform-rules-admin.md`**（admin flavor 已带） | scan.flavor |

**填占位符**（批量替换 shared 的 `<PLACEHOLDER>`）：
用 `scan-project.mjs` 输出的 `placeholders` 字段，批量替换 `.agents/skills/` / `.agents/workflows/` / `.agents/rules/` 下的占位符为实际值：

```bash
# 示例（AI 执行）：遍历 .agents/，把 <HTTP_LIB> → 实际库等
# 完成后验证：grep -rn '<PLACEHOLDER' .agents/ 应仅剩「待确认」项
```

### 其他应调整（提升准确度，按优先级）

| 位置 | 调整 | 优先级 | 来源 |
|------|------|--------|------|
| `.agents/hooks/high-risk-files.md` | **生成**项目高风险文件清单（具体路径：auth store / permission / 资金 api / 路由拦截 等），给 AI 读，与 `post-edit-check.mjs` 的 HIGH_RISK_KEYWORDS 互补 | 应做 | scan + api/store 分析 |
| `AGENTS.md` 项目结构段 | 按项目 src 布局调整（admin: views/router/layout；<FRAMEWORK>: pages/<MODULES>），让 AI 路由时懂目录 | 应做 | scan.dirStructure |
| `.agents/templates/*` 业务示例 | bug-report/changelog/release-note/test-plan 的业务链路示例词 → 你的业务 | 用时改 | 自然替换 |
| `.codebuddy/rules/project_rules.md` | 业务域清单（与 git-commit-rules scope 同步） | 可选 | scan.businessDomains |

> 通用无需调整（保持泛化）：`workflows/*`（流程）/ `skills/core/*`（方法论，占位符填即可）/ `skills/dev-*`（入口）/ `templates/*`（输出格式骨架）/ `.codex/hooks.json`（hook 注册）/ `.agents/README.md`（总览）。

## §5 校验与输出

- [ ] `pnpm check:adapters` 全绿（adapter 一致）。
- [ ] `grep -rn '<待确认>' .agents/` 列出未识别项 → 提示人工填。
- [ ] 跑一个 `dev-development`（或 prompt「请用 dev-development 描述一个简单需求」）确认 AI 能读 project 上下文、无引用断裂。
- [ ] 输出**接入报告**：
  - 识别结果：flavor / 技术栈 / 业务模块
  - 生成文件清单
  - 待人工确认项（业务术语 / 高风险链路 / 未识别项）
  - 占位符替换统计

## §6 Review Checklist

- [ ] `project-overview` / `folder-structure` / `api-standard` 必填完整？
- [ ] `business-glossary` 业务术语 + 高风险链路已人工确认（AI 草稿可能不全）？
- [ ] 占位符替换完成，`<待确认>` 项已逐个处理？
- [ ] `check:adapters` 全绿？
- [ ] dev-* workflow 实测能读 project 上下文？

## §7 边界

- **不替人工做业务判断**：业务术语 / 高风险链路 / 权限模型等需人工确认，AI 只给草稿。
- **不修改业务代码**：本 skill 只生成 `.agents/` 文档 + 填占位符，不动 src/。
- **可重跑**：项目变化后重跑，覆盖旧 project 文件（先 git diff 评审，避免丢人工修订）。
- **脚本零依赖**：`scan-project.mjs` 纯 Node 内置，任何项目可跑。
