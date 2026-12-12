# Git 工作流规范 (Git Workflow)

> **用途**: 定义需求交付过程中的Git分支管理、Commit规范、合并流程
> **核心原则**: 每个Jira子任务独立分支开发，Commit必须关联任务编号
> **更新频率**: 遵循此规范进行日常开发

---

## 📋 分支策略总览

```
main (生产分支)
  │
  ├── release/1.2.x (发布分支)
  │     │
  │     └── feature/SAAS-XXXX-01-order-list (功能分支 - 子任务01)
  │     ├── feature/SAAS-XXXX-02-order-detail (功能分支 - 子任务02)
  │     ├── feature/SAAS-XXXX-03-api-integration (功能分支 - 子任务03)
  │     └── ...
  │
  └── develop (开发分支，如使用)
```

### 分支命名规范

| 分支类型 | 命名格式 | 示例 | 说明 |
|---------|---------|------|------|
| **功能分支** | `feature/{PARENT_KEY}-{TASK_INDEX}-{short-name}` | `feature/SAAS-4902-01-order-list` | 每个Jira子任务一个分支 |
| **修复分支** | `fix/{PARENT_KEY}-{TASK_INDEX}-{short-name}` | `fix/SAAS-4902-05-payment-bug` | Bug修复任务 |
| **热修复** | `hotfix/{PARENT_KEY}-{description}` | `hotfix/SAAS-4902-critical-fix` | 紧急生产修复 |
| **发布分支** | `release/{version}` | `release/1.2.1` | 版本发布 |

---

## 🔄 完整Git工作流程

### Step 1: 创建功能分支

在开始每个子任务开发前，**必须**从最新的发布分支创建独立的功能分支：

```bash
# 1. 切换到目标发布分支并拉取最新代码
git checkout release/1.2.1
git pull origin release/1.2.1

# 2. 创建子任务功能分支
# 格式: feature/{父需求编号}-{子任务序号}-{简短描述}
git checkout -b feature/SAAS-4902-01-order-list

# 3. 确认当前分支
git branch --show-current
# 输出: feature/SAAS-4902-01-order-list ✅
```

**示例**: SAAS-4902 需求拆分为9个子任务，需要创建9个分支：

```bash
# 子任务1: 订单列表页
git checkout -b feature/SAAS-4902-01-order-list

# 子任务2: 订单详情页
git checkout -b feature/SAAS-4902-02-order-detail

# 子任务3: API对接
git checkout -b feature/SAAS-4902-03-api-integration

# ... 以此类推
```

---

### Step 2: 开发与提交（Commit规范）

#### Commit Message 格式（强制）

所有提交信息**必须**遵循以下格式：

```
{type}({scope}): {PARENT_KEY}-{TASK_KEY} {简短描述}

{详细描述（可选）}

📝 Jira: {TASK_URL}

⚠️ High Risk: {风险说明（如有）}

Co-Authored-By: {author} <{email}>
```

#### Type 类型

| Type | 说明 | 使用场景 |
|------|------|---------|
| `feat` | 新功能 | 新增页面、组件、API接口 |
| `fix` | Bug修复 | 修复问题、缺陷 |
| `style` | 样式调整 | UI修改、CSS变更（不影响逻辑） |
| `refactor` | 重构 | 代码重构（不新增功能也不修复bug） |
| `perf` | 性能优化 | 性能改进 |
| `test` | 测试相关 | 新增或修改测试用例 |
| `docs` | 文档 | 文档更新 |
| `chore` | 构建/工具 | 构建配置、依赖更新 |

#### Scope 范围

| Scope | 说明 | 示例 |
|-------|------|------|
| `order` | 订单模块 | `feat(order):` |
| `pay` | 支付模块 | `fix(pay):` |
| `auth` | 认证模块 | `refactor(auth):` |
| `mall` | 商城模块 | `feat(mall):` |
| `common` | 通用/跨模块 | `chore(common):` |

#### Commit Message 示例

✅ **正确示例**:

```text
# 新功能提交
feat(order): SAAS-4902-01 实现订单列表页UI和基础交互

- 完成订单列表页面布局
- 实现分页加载和筛选功能
- 对接订单列表API

📝 Jira: https://jira.example.com/browse/SAAS-4902-01

Co-Authored-By: Zhang San <zhangsan@example.com>
```

```text
# Bug修复提交
fix(pay): SAAS-4902-05 修复支付金额计算精度丢失问题

使用整数分计算避免浮点数精度丢失

📝 Jira: https://jira.example.com/browse/SAAS-4902-05

⚠️ High Risk: 涉及金融计算，需人工复核

Co-Authored-By: Li Si <lisi@example.com>
```

```text
# 重构提交
refactor(auth): SAAS-4902-08 重构Token续期逻辑

提取renewTokenLock为独立函数，增加错误处理

📝 Jira: https://jira.example.com/browse/SAAS-4902-08

⚠️ High Risk: 全局请求层修改

Co-Authored-By: Wang Wu <wangwu@example.com>
```

❌ **错误示例**:

```text
# ❌ 缺少Jira编号
feat(order): 实现订单列表页

# ❌ 格式不正确
fix bug

# ❌ 描述不清晰
update something

# ❌ 缺少scope
feat: SAAS-4902-01 order list page
```

---

### Step 3: 推送远程分支

```bash
# 推送当前功能分支到远程
git push -u origin feature/SAAS-4902-01-order-list

# 如果是首次推送，使用 -u 设置上游跟踪
# 后续可直接 git push
```

---

### Step 4: 创建 Merge Request / Pull Request

完成开发和自测后，创建合并请求将功能分支合并到主任务分支。

#### MR/PR 标题格式

```
[{PARENT_KEY}] {子任务名称} ({TASK_KEY})
```

**示例**:
```
[SAAS-4902] 订单列表页开发 (SAAS-4902-01)
[SAAS-4902] 订单详情页开发 (SAAS-4902-02)
[SAAS-4902] 支付流程Bug修复 (SAAS-4902-05)
```

#### MR/PR 描述模板

```markdown
## 📋 任务信息

- **父需求**: [SAAS-XXXX](https://jira.example.com/browse/SAAS-XXXX)
- **子任务**: [SAAS-XXXX-NN](https://jira.example.com/browse/SAAS-XXXX-NN)
- **任务标题**: {任务名称}
- **预估工时**: {Xh}
- **实际工时**: {Xh}

## 📝 变更说明

### 本次变更内容
- [ ] 变更点1
- [ ] 变更点2
- [ ] 变更点3

### 变更文件清单

#### ⚠️ 高风险文件（需人工复核）
- `src/xxx.ts` - 变更说明

#### 一般变更文件
- `src/pages/xxx.vue`
- `src/api/xxx.ts`

## ✅ 质量检查结果

| 检查项 | 结果 | 备注 |
|--------|------|------|
| ESLint | ✅ 通过 | 0 errors |
| TypeScript | ✅ 通过 | 0 errors |
| 构建验证 | ✅ 通过 | pnpm build:mp-weixin |
| 自测Checklist | ✅ 通过 | P0: 4/4, P1: 3/3 |
| Code Review | ✅ 通过 | CRITICAL: 0, MAJOR: 1 |

## 🧪 自测报告

详见: [自测报告链接]

### 必测场景（P0）

| # | 场景 | 操作步骤 | 预期结果 | 实际结果 | 通过 |
|---|------|---------|---------|---------|------|
| 1 | xxx | xxx | xxx | xxx | ✅ |

## 🔗 关联资源

- [原型链接](url)
- [设计稿](url) (如有)
- [Code Review报告](url)
- [测试录屏](url) (如有)

## ⚠️ 注意事项

- [ ] 如有特殊说明请在此列出
- [ ] 数据库迁移脚本（如有）
- [ ] 环境变量变更（如有）

## 👥 Reviewers

@reviewer1 @reviewer2

---

**测试环境**: http://test-env.example.com
**部署状态**: ✅ 已部署 / ⏳ 待部署
```

---

### Step 5: Code Review 流程

#### Review 检查清单

Reviewers 在审查 MR/PR 时，需确认以下项目：

##### 必须检查项（Blocking）

- [ ] **Commit格式**: 所有commit都包含正确的Jira任务编号
- [ ] **无VAF残留**: 无 `composables/stores/request.ts` 违规
- [ ] **技术栈合规**: 使用Alova/uview-plus/store/hooks/typings
- [ ] **ID类型正确**: ID字段使用string类型
- [ ] **无敏感信息**: 无硬编码密钥/Token/密码
- [ ] **ESLint/TypeCheck**: 本地已通过检查

##### 建议检查项（Non-blocking）

- [ ] 代码可读性：命名清晰、逻辑简洁
- [ ] 注释充分：复杂逻辑有注释说明
- [ ] 性能考虑：无明显性能问题
- [ ] 错误处理：异常情况有处理

#### Review 结论

| 结论 | 条件 | 操作 |
|------|------|------|
| ✅ **Approved** | 无Blocking问题，Non-blocking<5 | 可合并 |
| ✅ **Approved with Suggestions** | 有建议但非阻塞 | 可合并，建议后续优化 |
| ❌ **Changes Required** | 存在Blocking问题 | 需修改后重新提交 |
| ❌ **Rejected** | 存在严重问题或方向性错误 | 关闭MR，重新讨论方案 |

---

### Step 6: 合并到主任务分支

#### 合并策略

**推荐使用 Squash and Merge**（压缩合并）:

```bash
# 方式1: 使用Git命令（Squash Merge）
git checkout release/1.2.1
git merge --squash feature/SAAS-4902-01-order-list
git commit -m "feat(order): SAAS-4902-01 订单列表页开发 (#MR编号)"

# 方式2: 使用GitLab/GitHub界面（推荐）
# 在MR页面选择 "Squash and Merge" 按钮
```

**Squash Merge的优势**:
- 保持主分支历史整洁
- 自动生成包含所有变更的单一commit
- commit message可自定义（包含Jira编号）

#### 合并后的操作

```bash
# 1. 更新本地release分支
git checkout release/1.2.1
git pull origin release/1.2.1

# 2. 删除已合并的功能分支（可选，保持仓库整洁）
git branch -d feature/SAAS-4902-01-order-list
git push origin --delete feature/SAAS-4902-01-order-list

# 3. 更新Jira任务状态
# 将 SAAS-4902-01 状态从 "In Progress" 改为 "Done" 或 "Code Review"
```

---

## 📊 多任务并行开发场景

当父需求的多个子任务需要**并行开发**时：

```
时间线 →

开发者A: ──[Task-01]───[MR]───┐
                                ├──▶ [合并到release]──▶ [集成测试]
开发者B: ──[Task-02]───[MR]───┤
                                │
开发者C: ──[Task-03]───[MR]───┘
```

### 并行开发注意事项

1. **避免冲突**:
   - 不同任务尽量修改不同文件
   - 如需修改同一文件，提前沟通或按顺序开发
   - 经常 `git pull origin release` 同步最新代码

2. **依赖关系**:
   - Task-02 依赖 Task-01 → 等 Task-01 合并后再开始 Task-02
   - 无依赖的任务可以完全并行

3. **集成测试**:
   - 所有子任务合并后，进行**全量集成测试**
   - 确保各子任务之间没有冲突

---

## 🛠️ 提交辅助工具（推荐使用）

为了**引导**（而非强制）开发者遵循 Commit 规范，项目提供了两个辅助工具：

### 1. 标准化提交助手 `commit-helper.mjs`（`pnpm commit:helper`）

**功能**: 自动生成带 Jira 编号的标准 Commit Message，并记录到追踪文件

```bash
# 交互式模式（推荐新手使用）
pnpm commit:helper --task SAAS-4902-01

# 命令行模式
pnpm commit:helper \
  --task SAAS-4902-01 \
  --type feat \
  --scope order \
  "实现订单列表页"

# 管道方式：直接提交
pnpm commit:helper \
  --task SAAS-4902-01 "实现订单列表页" | git commit -F -
```

**输出示例**:
```
feat(order): SAAS-4902-01 实现订单列表页UI和分页加载

📝 Jira: https://jira.example.com/browse/SAAS-4902-01

Co-Authored-By: Zhang San <zhangsan@example.com>
```

**自动记录**: 每次使用会写入 Git 提交记录，后续通过 `commit-tracker.mjs`（`pnpm commit:tracker`） 扫描统计。

### 2. 提交记录追踪工具 `commit-tracker.mjs`（`pnpm commit:tracker`）

**功能**: 直接扫描 **Git 提交记录**（`git log`），检测 Jira 编号合规性，生成报告

```bash
# 扫描最近100条提交的合规性
pnpm commit:tracker scan --count 100

# 按开发者筛选
pnpm commit:tracker scan --author "Zhang San"

# 生成完整 Markdown 报告
pnpm commit:tracker report --output compliance_report.md

# 导出 JSON 数据供分析
pnpm commit:tracker export --format json
```

**工作原理**: 通过正则匹配 Git Commit Message，检测：
1. 是否包含 Jira 任务编号（如 `SAAS-4902-01`）
2. 格式是否符合规范（`type(scope): TASK-ID desc`）

**报告内容**:
- 总体合规率（百分比）
- 开发者排名表（谁执行得好，谁需要关注）
- 不合规提交清单（具体哪些提交缺少 Jira 编号）
- 改进建议

---

## 🔧 Git Hooks 配置（可选 - 已弃用）

> **注意**: 项目已从"强制拦截"转向"流程引导"模式。
> 以下 Hooks 配置仅供参考，如需强制执行可自行启用。

### 为什么不推荐强制 Hooks？

| 方式 | 优点 | 缺点 |
|------|------|------|
| **Git Hook 强制** | 100% 合规 | 引起反感、绕过方式多、无法统计 |
| **流程引导 + 追踪** | 可追溯、可统计、团队友好 | 需要定期检查报告 |

建议使用上面的 `commit-helper.mjs`（`pnpm commit:helper`）+ `commit-tracker.mjs`（`pnpm commit:tracker`）组合方案。

如仍需强制执行，参考以下配置：

### Commit Msg Hook (commit-msg)

创建 `.git/hooks/commit-msg`:

```bash
#!/bin/sh
#
# Commit Message 格式校验 Hook
# 强制要求包含 Jira 任务编号
#

COMMIT_MSG_FILE=$1
COMMIT_MSG=$(cat "$COMMIT_MSG_FILE")

# 正则匹配 Jira 编号格式 (如 SAAS-4902-01)
JIRA_PATTERN="(SAAS-[0-9]+-[0-9]+|[A-Z]+-[0-9]+)"

if ! echo "$COMMIT_MSG" | grep -qE "$JIRA_PATTERN"; then
    echo ""
    echo "❌ ERROR: Commit message must contain a Jira task number!"
    echo ""
    echo "Expected format:"
    echo "  feat(scope): SAAS-XXXX-NN description"
    echo ""
    echo "Example:"
    echo "  feat(order): SAAS-4902-01 implement order list"
    echo ""
    exit 1
fi

# 检查是否有描述内容（至少10个字符）
if [ ${#COMMIT_MSG} -lt 20 ]; then
    echo ""
    echo "❌ ERROR: Commit message too short!"
    echo "Please provide a meaningful description (at least 20 characters)."
    echo ""
    exit 1
fi

exit 0
```

**安装Hook**:
```bash
# 复制到.git/hooks目录
cp .githooks/commit-msg .git/hooks/commit-msg
chmod +x .git/hooks/commit-msg
```

### Pre-push Hook (pre-push)

创建 `.git/hooks/pre-push`:

```bash
#!/bin/sh
#
# Pre-push Hook
# 推送前自动运行质量检查
#

echo "🔍 Running pre-push checks..."

# 运行 ESLint
echo "  ▶ Running ESLint..."
if ! pnpm lint; then
    echo "❌ ESLint check failed! Please fix errors before pushing."
    exit 1
fi

# 运行 TypeScript 检查
echo "  ▶ Running TypeScript check..."
if ! pnpm type-check; then
    echo "❌ TypeScript check failed! Please fix type errors before pushing."
    exit 1
fi

echo "✅ All checks passed! Pushing..."
exit 0
```

---

## 🚫 禁止事项

### 绝对禁止

- ❌ **直接在 `main` / `release` 分支上开发**
- ❌ **Commit 不包含 Jira 任务编号**
- ❌ **将未完成的代码推送到主分支**
- ❌ **Force Push 到公共分支**（除了自己的feature分支）
- ❌ **提交包含敏感信息**（密码/Token/API Key）

### 强烈不建议

- ⚠️ 一个分支包含多个不相关的子任务
- ⚠️ Commit message 过于简略（如 "fix", "update"）
- ⚠️ 长期不更新的分支（超过3天未合并）
- ⚠️ 大量的小commit（应该合理squash）

---

## 📈 Git 工作流 Checklist

### 开始开发前

- [ ] 已确认要开发的子任务编号（SAAS-XXXX-NN）
- [ ] 已从最新 `release` 分支创建功能分支
- [ ] 分支命名符合规范：`feature/SAAS-XXXX-NN-short-name`
- [ ] 已了解任务需求和验收标准

### 开发过程中

- [ ] 每次Commit都包含正确的Jira编号
- [ ] Commit message 符合 `{type}({scope}): SAAS-XXXX-NN description` 格式
- [ ] 高风险代码标记了 `⚠️ High Risk`
- [ ] 定期同步主分支：`git pull origin release`

### 提交MR/PR前

- [ ] 本地 `pnpm lint` 通过
- [ ] 本地 `pnpm type-check` 通过
- [ ] 自测 Checklist 完成（P0必测项100%通过）
- [ ] MR/PR 描述完整（包含任务信息、变更说明、自测结果）
- [ ] 已通知 Reviewers

### 合并后

- [ ] 功能分支已删除（本地+远程）
- [ ] Jira 子任务状态已更新为 Done/Closed
- [ ] 通知相关人员（产品/测试）

---

## 🆘 常见问题

### Q1: 如何处理合并冲突？

```bash
# 1. 先切换到主分支，拉取最新代码
git checkout release/1.2.1
git pull origin release/1.2.1

# 2. 切回功能分支，rebase主分支
git checkout feature/SAAS-4902-01-order-list
git rebase release/1.2.1

# 3. 解决冲突（如有）
# 编辑冲突文件，解决后：
git add <conflicted-file>
git rebase --continue

# 4. 强制推送（因为rebase改变了历史）
git push --force-with-lease origin feature/SAAS-4902-01-order-list
```

### Q2: 一个Commit对应多个子任务怎么办？

**不允许**。每个Commit只能关联一个子任务。如果改动涉及多个子任务：
- 拆分为多个Commit，每个关联对应的子任务
- 或者创建一个新的集成任务来涵盖这些改动

### Q3: 如何撤销已经push的Commit？

```bash
# 如果是最近的Commit，且未合并到主分支
git revert <commit-hash>  # 推荐：创建新的撤销Commit
# 或
git reset --soft HEAD~1   # 危险：会改变历史，需force push

# 如果已经合并到主分支
git revert <merge-commit-hash>  # 只能revert
```

### Q4: 如何查看某个任务的所有Commit？

```bash
# 查看某个子任务的所有Commit
git log --oneline --grep="SAAS-4902-01"

# 查看某个父需求下所有子任务的Commit
git log --oneline --grep="SAAS-4902"
```

---

## 📚 相关文档

- [Commitlint 规范](https://github.com/conventional-changelog/commitlint)
- [Conventional Commits](https://www.conventionalcommits.org/)
- 项目 `.agents/rules/project-rules.md`
- 项目 `Git分支管理规范.md`

---

*最后更新: 2026-07-25*
*适用于: dev-delivery-lifecycle 技能*
