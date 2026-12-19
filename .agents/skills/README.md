# Skill Router（AAIF 一级平铺索引）

> 所有 Skill 统一一级平铺在 `.agents/skills/<name>/SKILL.md`，原生兼容 AAIF / Claude Code / Codex / OpenCode 自动发现。
> 先查根 `AGENTS.md` 与 `.agents/stack-profile.json` 确认已安装的技术栈 Flavor，按任务按需读取，禁止一次性全量加载造成上下文稀释。

## 1. 工作流 Skills（10 个正交 `dev-*`）

| 入口 | 定位与覆盖 |
| :--- | :--- |
| `dev-discover` | `product` 商业立项调研 / `grill` 逐题盘问澄清 / `breakdown` 需求与微任务拆解 |
| `dev-development` | 新功能、页面、接口与全栈切片主开发流（先读后写 + 契约先行 + 实跑验证 + 自审） |
| `dev-bugfix` | Bug 复现、根因定位、最小安全修复与回归单测 |
| `dev-refactor` | 行为不变前提下的结构重构与性能优化（锁基线 → 小步演进 → 前后对比） |
| `dev-review` | `self` 提交前自审 / `pr` 独立上下文 PR 审查（六维清单，`[CRITICAL]` 清零） |
| `dev-test` | `impact` Diff 影响面回归清单 / `verify` 交互式浏览器运行态验收 |
| `dev-gate` | 研发四阶段质量门禁：`dor`（开发前）/ `dod`（提测前）/ `release`（上线前）/ `retro`（迭代复盘） |
| `dev-release` | 发版冻结、构建冒烟、受控合并打标与回滚预案 |
| `dev-task` | 任务系统 Provider 契约入口（默认人工清单；安装 `jira` / `github-issues` 插件后自动路由） |
| `dev-orchestrate` | 主控 + Worker 多 Agent 编排：角色映射、任务 DAG 派发、交叉评审与证据验收 |

## 2. 通用领域能力 Skills（6 个高密度自包含包）

| 入口 | 覆盖领域 | 扁平 `references/` |
| :--- | :--- | :--- |
| `engineering-craft` | 极简编码哲学、三次法则、契约先行与抽象准入五问 | `reusable-abstraction.md` |
| `stability-security` | 安全防越权、SSRF/SSE、容错幂等、性能预算与高风险链路红线 | `performance.md`、`ssrf-and-sse-safety.md` |
| `testing-qa` | L0–L4 分层验收、四象限测试、运行态验证与浏览器联调 | `browser-qa.md` |
| `design-craft` | 视觉品味、异步四态、防溢出防御布局与微交互工艺 | `design-taste.md`、`interaction-craft.md` |
| `git-delivery` | 提交规范、PR 拆分、分支合并、打标与安全回滚红线 | — |
| `memory-governance` | 上下文经济、Subagent 委派隔离、复利记忆与架构体检 | — |

## 3. 技术栈专项 Skills（按安装项动态挂载）

- 已安装的技术栈 Flavor Skill 会被 `init-template.mjs` 直接平铺安装到 `.agents/skills/<flavor-skill>/SKILL.md`，并在根 `AGENTS.md` 动态渲染精确路径。
- **原则**：只加载当前项目已安装的 Flavor Skill，严禁读取或臆造未安装技术栈的约定。

## 4. 高风险链路强制叠加

涉及以下任一链路时，必须叠加阅读 `stability-security` + `testing-qa`，并在收尾委派 `diff-reviewer` 独立审查、标注 **High Risk**：

- 认证、授权、多租户隔离与数据边界
- 支付、订单、退款、配额、计费与 Webhook 幂等
- 数据库迁移、共享契约、全局请求拦截与构建发布配置

## 5. 新增或引入第三方 Skill 纪律

- 必须采用一级目录 `<name>/SKILL.md` + 单层扁平 `references/<topic>.md`（禁止二次嵌套目录）。
- 第三方 Skill 仅吸收方法论并本地化，禁止直接执行未经审计的第三方脚本。
- 新增后运行 `npm run check:skills` 与 `npm run check:links` 校验规范与可达性。
