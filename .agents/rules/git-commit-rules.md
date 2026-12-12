# Git Commit Rules

> 来源：`@commitlint/config-conventional`、`.commitlintrc.cjs`、git 历史
> 最后校准：2026-07-07
> 强制入口：husky `commit-msg` 钩子（`.husky/commit-msg` → `commitlint --edit`），不合规直接拒绝提交。

## 核心格式

```text
<type>(<scope>): <subject>
<空行>
<body>
<空行>
<footer>
```

- `type`：**单一**，必填，小写，必须在白名单内。
- `scope`：可选，模块名小写连字符（历史用法宽松，不强制枚举，见下方推荐）。
- `subject`：祈使句，结尾不加句号。中文 / 英文均可。
- `body`：解释"为什么"和"做了什么"，每项用 `-` 起行。
- `footer`：`BREAKING CHANGE: <说明>` 或 issue 引用（如 `Closes #123`）。

## type 选型（单一，按主要变更选）

| type | 用于 | 易混淆判定 |
| --- | --- | --- |
| `feat` | 新功能 / 新页面 / 新接口 / 新物料 | 既有功能调整 → `refactor` |
| `fix` | bug 修复（用户可感知的错误行为） | 内部结构调整 → `refactor` |
| `refactor` | 结构 / 命名 / 抽象调整，既非新增也非修 bug | |
| `perf` | 性能优化（包体 / 启动 / 渲染） | |
| `style` | 格式 / 命名修正，不改逻辑 | 改了逻辑 → `fix` 或 `refactor` |
| `docs` | 文档 / `CLAUDE.md` / `docs/guide` / `rules` | |
| `build` | 构建链（`vite-plugins`、`vite.config`、`scripts` 构建脚本、依赖） | 业务源码改动别用 `build` |
| `chore` | 版本 bump、配置微调、杂务 | |
| `ci` | CI 配置 | |
| `revert` | 回滚某次提交 | |
| `test` | 测试 | |

**复合变更取主体**：一次提交既重构又修 bug，按权重更高的那个选 `type`，其余写进 `body`。

> **禁止 `refactor & fix` 这种复合 type**：commitlint `type-enum` 解析失败 → 连带 `type-empty` + `subject-empty`，整条提交被拒。

## 推荐 scope（软指引，不强制）

历史用法宽松（甚至出现过中文 scope），故 commitlint **不枚举 scope**。优先用模块名，保持团队一致：

- 核心模块：`schema`、`store`、`api`、`http`、`router`、`hooks`、`utils`、`components`、`services`、`config`、`tabbar`、`pages`
- 模块：`<BUSINESS_DOMAINS>`、`<BUSINESS_DOMAINS>`、`<BUSINESS_DOMAINS>`、`<BUSINESS_DOMAINS>`、`<BUSINESS_DOMAINS>`、`<BUSINESS_DOMAINS>`
- 基础设施：`build`（vite-plugins / scripts）、`theme`、`im`、`live`、`pay`、`track`
- 多 scope 用逗号：`feat(qianyueji, schema, config)`（conventional 允许）

> 新增模块时**无需**改 `.commitlintrc.cjs`；只需在本表补一行保持团队共识。

## header 长度

- 上限 120 字符（`.commitlintrc.cjs` 已放宽，默认 100）。
- 中文注意：1 汉字 = 1 字符。标题写不下时把细节下沉到 `body`，`subject` 只留主干。

## 模板（可复制）

```text
<type>(<scope>): <动词起头的简短描述>

- 改动点 1（为什么 / 做了什么）
- 改动点 2

BREAKING CHANGE: <如有破坏性变更必填>
```

正例（取自本项目历史）：

```text
feat(schema): 完成saas与千悦集双项目全量schema页面物化与变种适配
refactor(schema): 替换运行时SchemaRenderer为codegen项目覆盖页，清理废弃代码
fix(<BUSINESS_DOMAINS>): 修复优惠券叠加规则校验算法
build(vite-plugins): 主题变量守卫正则回溯修复与 process 依赖收敛
```

反例（会被 husky 拒绝）：

```text
refactor & fix: xxx        ❌ 复合 type，type-enum 拒绝
Refactor(schema): xxx      ❌ type 必须小写
更新了登录页面              ❌ 缺 type 与冒号
```

## 提交拆分启发式

一次提交只做一件事（Atomic commit），便于回溯与审阅。遇到以下信号时，应**建议**拆分为多次提交，而非塞进单个 commit：

1. **不同关注点**：互不相关的功能 / 模块改动应拆分。
2. **不同 type**：不要把 `feat`、`fix`、`refactor` 混在同一提交（`type` 必须单一，复合 type 会被 husky 拒绝）。
3. **文件模式分组**：源代码 vs 文档 / 测试 / 配置分组提交。
4. **规模阈值**：超大 diff（如 > 300 行或跨多个顶级目录）建议拆分。
5. **可回滚性**：确保每个提交可独立回退。

拆分时为每组给出 pathspec，便于执行 `git add <paths>` 后分别提交：

```text
- feat(<BUSINESS_DOMAINS>): 新增 XX 页面骨架屏    ← src/<MODULES>/<BUSINESS_DOMAINS>/pages/**
- docs(guide): 更新骨架屏使用说明                 ← docs/**
- test(<BUSINESS_DOMAINS>): 补充 XX 测试          ← 对应测试目录
```

> 拆分仅是建议，是否执行由用户决定；不替用户直接拆分提交（提交动作需用户确认）。

commit message 保持**纯文本，不加 emoji**（如个别仓库历史约定要 emoji，按该仓库历史为准）。

## AI 自检

AI 生成 / 审查 commit message 前：

1. `type` 是否**单一**且在白名单（对照上表）。
2. 是否选了主体变更对应的 `type`（多类变更取权重最高，禁止复合）。
3. `scope` 是否用推荐列表里的模块名（不强求，但保持团队一致）。
4. `header` 是否 ≤ 120 字符。
5. `subject` 是否祈使句、无结尾句号。

不合规时 husky `commit-msg` 会拒绝；用 `git commit --amend` 改 message 再提交，**禁止 `--no-verify` 绕过**。
