---
name: git-commit
description: 生成/审查/修复 commit message，对齐 husky（任务号前置 + Conventional Commits + scope + header ≤120）。触发：提交、commit message、husky 拦截、commitlint、任务号、--amend
freedom: low
---

# Git Commit Skill

## 1. Skill 目标

本 Skill 用于规范 AI 生成、审查和修复 Git commit message，确保提交信息符合项目的 **Jira 任务号 + Conventional Commits** 格式，通过 husky `commit-msg` 拦截。

关联文档：

- `USAGE_GUIDE.md` — Jira CLI 工具使用规范（任务号要求来源）
- `.agents/rules/git-commit-rules.md` — 提交格式规则（红线）
- `.agents/skills/core/git-mr-skill.md` — 分支 / MR / Review 响应
- `.agents/skills/core/quality-gates-skill.md` — 门禁与 CI

## 2. 适用场景

- 生成 commit message。
- 审查用户已有的 commit message 是否合规。
- husky 拦截后的修复引导。
- 提交拆分建议。
- 多任务号场景处理。

### 不适用

- 分支命名 / MR 描述 / Review 响应 → `git-mr-skill.md`
- 发布检查与回滚 → `release-skill.md`
- 门禁与 CI 配置 → `quality-gates-skill.md`

## 3. 核心格式

```text
<任务号> <type>(<scope>): <subject>
```

| 字段 | 必填 | 说明 | 示例 |
| --- | --- | --- | --- |
| 任务号 | ❌ 推荐 | Jira 任务号，大写，`<KEY>-<数字>`。不带也能提交（warning 提醒） | `SAAS-4853` |
| type | ✅ | conventional commit 类型，单一、小写 | `feat` / `fix` / `refactor` |
| scope | ❌ | 模块名（软指引） | `(mall)` / `(schema)` |
| subject | ✅ | 简明描述，祈使句，无结尾句号 | `实现商品详情页` |

两种格式均支持：

```text
SAAS-4853 feat(mall): 新增骨架屏    ← 推荐（带任务号，Jira 自动归档）
feat(mall): 新增骨架屏              ← 允许（不带任务号，warning 提醒）
```

多任务号用逗号分隔：`SAAS-4853,SAAS-4854 refactor: 统一重构`

完整 type 白名单和 scope 推荐见 `.agents/rules/git-commit-rules.md`。

## 4. 生成流程

### 4.1 收集任务号

生成 commit message 时，**推荐**带上 Jira 任务号（用于 Jira 自动归档和工时统计），但不强制：

1. **从用户上下文获取**：用户在对话中提到的任务号（如"帮我提交 SAAS-4853 的改动"）。
2. **从分支名推断**：分支命名 `<type>/<summary>-<issue>`（如 `feat/goods-detail-SAAS-4853` → `SAAS-4853`）。
3. **主动询问**：如果改动明确对应某个 Jira 任务但无法从上下文推断任务号，可主动询问。如果确实不对应 Jira 任务（如纯重构、chore），可不带任务号。

> 任务号是推荐而非强制。不带任务号也能提交（commitlint 给 warning 但不阻断）。带任务号可被 Jira CLI 工具自动归档。

### 4.2 判定 type

按主要变更选 type（多类变更取权重最高）：

| 信号 | type |
| --- | --- |
| 新增文件 / 新页面 / 新接口 / 新功能 | `feat` |
| 修复用户可感知的 bug | `fix` |
| 结构 / 命名 / 抽象调整（非新增非修 bug） | `refactor` |
| 包体 / 启动 / 渲染性能优化 | `perf` |
| 格式 / 命名修正（不改逻辑） | `style` |
| 文档 / rules / guide | `docs` |
| vite-plugins / scripts / vite.config / 依赖 | `build` |
| 版本 bump / 配置微调 | `chore` |
| CI 配置 | `ci` |
| 回滚某次提交 | `revert` |
| 测试 | `test` |

> 禁止复合 type（如 `refactor & fix`）→ commitlint `type-enum` 拒绝。

### 4.3 判定 scope

从改动文件路径推断 scope：

| 路径 | scope |
| --- | --- |
| `src/subPackages/Mall/**` | `Mall` |
| `src/subPackages/JTLive/**` | `JTLive` |
| `src/subPackages/Message/**` | `Message` |
| `src/http/**`、`src/api/**` | `http` / `api` |
| `src/store/**` | `store` |
| `src/hooks/**` | `hooks` |
| `src/components/**` | `components` |
| `src/schema/**` | `schema` |
| `config/projects/**` | `config` |
| `docs/guide/**` | `guide` |
| `scripts/**`、`vite.config.ts` | `build` |

跨模块改动用逗号：`SAAS-4853 feat(qianyueji, schema, config): xxx`

### 4.4 生成 subject

- 祈使句（中文直接描述动作即可，如"实现商品详情页"而非"实现了商品详情页"）。
- 不加结尾句号。
- 简明扼要，细节下沉到 body。
- 含任务号前缀后 header 总长 ≤ 120 字符。

### 4.5 生成 body（可选但推荐）

```text
SAAS-4853 feat(mall): 新增商品详情页骨架屏

- 商品详情页加载期间展示骨架屏，降低白屏感知
- 复用 Skeleton 组件，按楼层粒度配置占位
- 移除旧的 loading spinner 方案
```

## 5. 审查流程

审查用户已有的 commit message 时，按以下顺序检查：

1. **任务号**：开头是否有大写 Jira 任务号？→ 无则建议 `git commit --amend` 补充。
2. **type**：是否单一、小写、在白名单内？→ 不合规则建议修改。
3. **subject**：是否非空、无结尾句号、祈使句？→ 不合规则建议修改。
4. **header 长度**：含任务号是否 ≤ 120 字符？→ 超长则建议精简或拆 body。
5. **scope**：是否对齐模块名？（软指引，不强制）

## 6. husky 拦截与警告处理

当 `git commit` 被 commitlint 拒绝（error）或警告（warning）时：

### 6.1 诊断错误

commitlint 错误信息会指明违规规则：

| 错误规则 | 含义 | 修复 |
| --- | --- | --- |
| `jira-ticket` | 缺少任务号 | 补充任务号（warning 不阻断；推荐补充以支持 Jira 归档，可不改） |
| `type-enum` | type 不在白名单 | 改为合法 type |
| `type-empty` | 无法解析 type | 检查格式是否正确（任务号后空格 + type + 冒号） |
| `subject-empty` | 缺少描述 | 补充 subject |
| `header-max-length` | 超过 120 字符 | 精简 subject，细节下沉 body |

### 6.2 修复操作

```bash
# 修改最近一次提交信息（代码不变，只改 message）
git commit --amend -m "SAAS-4853 feat: 正确的描述"

# 如果需要同时补充 body
git commit --amend -m "SAAS-4853 feat(mall): 新增骨架屏" -m "- 降低白屏感知"

# 修改更早的提交（交互式 rebase，谨慎使用）
git rebase -i HEAD~3  # pick → reword
```

> **禁止 `--no-verify` 绕过**。`--no-verify` 会跳过 commitlint 校验，导致不合规提交（错误 type、超长 header 等）进入仓库。任务号缺失只是 warning 不阻断，但其他规则（type-enum 等）仍是 error 会拒绝。

## 7. 多任务号处理

一条提交涉及多个 Jira 任务时：

```text
SAAS-4853,SAAS-4854 refactor(mall): 订单与售后流程统一重构
```

- 任务号逗号分隔，第一个任务号被 Jira CLI 工具用于主归档。
- 所有任务号都会被识别并分别归档。
- 逗号后可有可无空格（`SAAS-4853,SAAS-4854` 和 `SAAS-4853, SAAS-4854` 均可）。

## 8. 例外情况（ignores）

以下自动生成的提交不带任务号，但不会被拦截（`.commitlintrc.cjs` 的 `ignores` + `defaultIgnores`）：

| 类型 | 匹配规则 | 示例 |
| --- | --- | --- |
| Merge commit | `defaultIgnores`，以 `Merge ` 开头 | `Merge branch 'feat/xxx' into dev` |
| Revert commit | `defaultIgnores`，以 `Revert ` 开头 | `Revert "SAAS-4853 feat: xxx"` |
| changesets version | `ignores`，包含 `version packages` | `chore(release): version packages` |
| RELEASING | `ignores`，以 `RELEASING:` 开头 | `RELEASING: v1.2.1` |

> 这些是自动化工具的提交，不涉及人工工时统计，无需任务号。

## 9. 输出格式

AI 生成 commit message 时的输出：

    ## Commit Message

    SAAS-4853 feat(mall): 新增商品详情页骨架屏

    ## 任务号来源

    （说明任务号从哪里获取：用户指定 / 分支名推断）

    ## Type 判定

    （说明为什么选这个 type）

    ## Validation

    - [ ] header ≤ 120 字符
    - [ ] type 在白名单内
    - [ ] 任务号格式正确（大写 KEY-数字）

## 10. 检查清单

```text
[ ] 任务号：有则大写 Jira 任务号（推荐，非强制）
[ ] 任务号来源：非编造，来自用户 / 分支名（有任务号时）
[ ] type：单一、小写、在白名单内
[ ] scope：对齐模块名（可选）
[ ] subject：祈使句、无结尾句号、非空
[ ] header 长度：含任务号 ≤ 120 字符
[ ] body：细节已下沉（如有）
[ ] 无 --no-verify 绕过
```

## 11. 禁止事项

- 禁止编造任务号（必须从用户或分支名获取，无法获取时不带即可）。
- 禁止复合 type（如 `refactor & fix`）。
- 禁止建议使用 `--no-verify` 绕过校验。
- 禁止在 commit message 中使用 emoji。
- 禁止把任务号放在 type 之后（必须在最前面）。
- 禁止使用小写任务号（`saas-4853` 不被解析，需大写 `SAAS-4853`）。
