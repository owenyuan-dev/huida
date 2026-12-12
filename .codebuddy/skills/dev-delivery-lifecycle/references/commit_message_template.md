# Git Commit Message 模板规范

> **用途**: dev-delivery-lifecycle Phase 4 编码提交时强制使用
> **原则**: 每次 Commit 必须关联 Jira 子任务编号，无子任务编号的提交视为不合规
> **兼容**: 遵循项目 `commitlint.config.js`（@commitlint/config-conventional）
> ✅ **已对齐 husky（2026-08-12）**：任务号前置 `<任务号> type(scope): <subject>`，与 `.agents/rules/git-commit-rules.md` 一致。

---

## ⛔ 前置约束

**编码前必须先校验 Jira 父需求下已创建对应子任务**，否则不得开始编码。
Commit Message 中的子任务编号必须来自已创建的 Jira 子任务，禁止编造编号。

### 配置 Jira 令牌（首次使用必读）

每位开发者需在本地配置个人 Jira 令牌（不提交到 Git）：

```powershell
# 1. 复制模板（仅首次）
Copy-Item env/.jira.local.example env/.jira.local

# 2. 编辑 env/.jira.local，替换为你的 Jira Personal Access Token
#    获取方式：登录 Jira → 个人资料 → 个人访问令牌 → 创建
notepad env/.jira.local
```

> ⚠️ **为什么用 `.jira.local` 而非 `.env.local`？**
> 项目 `vite.config.ts` 设置了 `envDir: "env"`，Vite 会加载 `env/.env.local`。
> 为避免 Jira 令牌与 Vite 本地环境覆盖混在同一文件，使用独立的 `.jira.local`。

`.jira.local` 已被 `.gitignore` 的 `*.local` 规则忽略，不会提交。

### 校验子任务

方式 1：jira-workflow 工具（推荐，通道与凭据配置见 `.agents/workflows/jira-ops.md` §1/§5）
```bash
python -m jira_workflow issue-info SAAS-XXXX   # 或 MCP：mcp__jira-workflow__issue_info(key="SAAS-XXXX")
```

方式 2：PowerShell 直接调用（需先加载本地配置）
```powershell
# 加载 .jira.local 到环境变量
Get-Content env/.jira.local | ForEach-Object {
    if ($_ -match '^\s*([^#=]+)=(.+)$') {
        Set-Item -Path "env:$($matches[1].Trim())" -Value $matches[2].Trim()
    }
}
$h=@{Authorization="Bearer $env:JIRA_TOKEN"}
(Invoke-RestMethod -Uri "$env:JIRA_BASE_URL/rest/api/2/issue/SAAS-XXXX?fields=subtasks" -Headers $h).fields.subtasks | Select-Object key, @{n='summary';e={$_.fields.summary}}
```

---

## 📋 Commit Message 格式（任务号前置）

```
{SUBTASK_KEY} {type}({scope}): {简短描述}

{改动说明（可选，每行一个改动点，以 - 开头）}

关联父需求: {PARENT_KEY}
子任务: {SUBTASK_KEY1} {SUBTASK_KEY2} ...
```

> ⚠ **任务号必须在 type 之前**（任务号前置），否则 husky `headerPattern` 解析失败，提交被拒。

### 字段说明

| 字段 | 必填 | 说明 | 示例 |
|------|------|------|------|
| `SUBTASK_KEY` | ✅ | Jira 子任务编号（**必须前置**） | SAAS-4945 |
| `type` | ✅ | commitlint 枚举类型（单一） | feat / fix / refactor / perf / style / test / docs / build / chore / revert |
| `scope` | ❌ | 模块/作用域（小写） | marketing / order / user / auth / mall / common |
| 简短描述 | ✅ | 不超 50 字符，动词开头 | 类型契约扩展 |
| 改动说明 | ❌ | 列出关键改动点 | - 新增 CASH_RED_PACKET 枚举 |
| 关联父需求 | ✅ | Jira 父需求编号 | SAAS-4743 |
| 子任务 | ✅ | 本次提交关联的所有子任务编号 | SAAS-4945 SAAS-4946 |

### type 枚举（与 commitlint.config.js 一致）

| type | 说明 | 使用场景 |
|------|------|---------|
| `feat` | 新增功能 | 新增页面、组件、API |
| `fix` | Bug 修复 | 修复问题、缺陷 |
| `refactor` | 重构 | 既不是新功能也不是修复 |
| `perf` | 性能优化 | 性能改进 |
| `style` | 样式调整 | UI/CSS 变更（不影响逻辑） |
| `test` | 测试相关 | 新增/修改测试用例 |
| `docs` | 文档 | 文档更新 |
| `build` | 构建 | 构建系统/依赖变更 |
| `chore` | 杂项 | 不修改源码的变更 |
| `revert` | 回滚 | 回滚之前的提交 |
| `merge` | 合并 | 分支合并 |

---

## ✅ 正确示例

### 示例1：单子任务提交

```
SAAS-4945 feat(marketing): 类型契约扩展

- MarketingAwardTypeEnum 新增 CASH_RED_PACKET=3
- conditionRule 新增 watchTime 字段
- 新增 CashRedPacketOption 类型

关联父需求: SAAS-4743
子任务: SAAS-4945
```

### 示例2：多子任务合并提交（紧密关联任务单分支场景）

```
SAAS-4947,SAAS-4948 feat(marketing): 条件门槛多选与现金红包奖品

- 条件门槛改为多选(消费满+观看时长)
- 奖品设置新增现金红包类型
- buildDTO/fillForm/校验扩展

关联父需求: SAAS-4743
子任务: SAAS-4947 SAAS-4948
```

### 示例3：Bug 修复

```
SAAS-4951 fix(marketing): 修复观看时长回显丢失问题

编辑回显时 watchTime 未正确映射到 NTimePicker

关联父需求: SAAS-4743
子任务: SAAS-4951
```

### 示例4：无 scope（跨模块/通用）

```
SAAS-4960 refactor: 统一 ID 字段为 string 类型

关联父需求: SAAS-4743
子任务: SAAS-4960
```

---

## ❌ 错误示例

```
# ❌ 任务号后置（husky headerPattern 解析失败，提交被拒）
feat(marketing): SAAS-4945 类型契约扩展

# ❌ 缺少子任务编号（warning，建议补充）
feat(marketing): 实现现金红包功能

# ❌ 缺少 type
SAAS-4945 类型契约扩展

# ❌ 描述过于简略
SAAS-4945 fix: bug

# ❌ 未关联父需求
SAAS-4945 feat(marketing): 类型契约扩展

- 新增枚举
```

---

## 🔧 使用方式

### 方式1：直接使用模板（推荐）

```bash
git commit -m "SAAS-4945 feat(marketing): 类型契约扩展" \
  -m "- MarketingAwardTypeEnum 新增 CASH_RED_PACKET=3" \
  -m "- conditionRule 新增 watchTime 字段" \
  -m "关联父需求: SAAS-4743" \
  -m "子任务: SAAS-4945"
```

### 方式2：使用提交助手脚本

```bash
pnpm commit:helper \
  --task SAAS-4945 --type feat --scope marketing "类型契约扩展"
```

### 方式3：配置 git commit 模板（可选）

```bash
# 将本文件设为 git commit 模板
git config commit.template .agents/skills/dev-delivery-lifecycle/references/commit_message_template.txt
```

---

## 📊 合规校验

提交后可用 `commit-tracker.mjs` 校验合规率：

```bash
# 扫描最近提交的 Jira 编号合规性
pnpm commit:tracker scan --count 20

# 生成合规报告
pnpm commit:tracker report
```

合规标准：Commit Message 必须包含 `SAAS-XXXX` 格式的子任务编号。

---

*最后更新: 2026-07-25*
*适用于: dev-delivery-lifecycle 技能*
