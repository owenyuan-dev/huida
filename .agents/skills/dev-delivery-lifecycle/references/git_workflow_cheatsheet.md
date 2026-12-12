# Git 工作流快速参考卡 (Git Workflow Cheatsheet)

> **打印或收藏此文档，方便日常开发时快速查阅**
> **适用于**: dev-delivery-lifecycle 技能

---

## 🚀 快速开始（5分钟上手）

### 1️⃣ 创建分支并开发

```bash
# 从最新release分支创建功能分支
git checkout release/1.2.1 && git pull
git checkout -b feature/SAAS-4902-01-order-list

# 开发...
# 编写代码...

# 提交（必须包含Jira编号！）
git add .
git commit -m "feat(order): SAAS-4902-01 实现订单列表页UI和分页

📝 Jira: https://jira.example.com/browse/SAAS-4902-01"
```

### 2️⃣ 推送并创建MR

```bash
# 推送到远程
git push -u origin feature/SAAS-4902-01-order-list

# 在GitLab/GitHub创建Merge Request:
# 标题: [SAAS-4902] 订单列表页开发 (SAAS-4902-01)
```

### 3️⃣ 合并后清理

```bash
# 切回release分支
git checkout release/1.2.1 && git pull

# 删除已合并的功能分支
git branch -d feature/SAAS-4902-01-order-list
git push origin --delete feature/SAAS-4902-01-order-list
```

---

## 📝 Commit Message 格式速查

### ✅ 正确示例

```bash
# 新功能
feat(order): SAAS-4902-01 实现订单列表页UI和分页加载

# Bug修复
fix(pay): SAAS-4902-05 修复支付金额精度丢失问题

# 重构
refactor(auth): SAAS-4902-08 重构Token续期逻辑

# 样式调整
style(ui): SAAS-4902-03 调整订单卡片间距和颜色

# 文档更新
docs(readme): SAAS-4902 更新订单模块README
```

### ❌ 错误示例

```bash
# ❌ 缺少Jira编号
feat(order): 实现订单列表页

# ❌ 格式不正确
fix bug
update something

# ❌ 缺少scope
feat: SAAS-4902-01 order list page
```

### 📋 Type 类型一览

| Type | 说明 |
|------|------|
| `feat` | 新功能 |
| `fix` | Bug修复 |
| `style` | 样式调整（不影响逻辑） |
| `refactor` | 重构 |
| `perf` | 性能优化 |
| `test` | 测试相关 |
| `docs` | 文档 |
| `chore` | 构建/工具 |

---

## 🔧 分支命名规范

```
feature/{PARENT_KEY}-{TASK_INDEX}-{short-name}
         ↑            ↑           ↑
    父需求编号     子任务序号    简短描述(小写连字符)
```

**示例**:

| 子任务 | 分支名 |
|--------|--------|
| SAAS-4902-01 订单列表页 | `feature/SAAS-4902-01-order-list` |
| SAAS-4902-02 订单详情页 | `feature/SAAS-4902-02-order-detail` |
| SAAS-4902-03 API对接 | `feature/SAAS-4902-03-api-integration` |
| SAAS-4902-05 支付Bug修复 | `fix/SAAS-4902-05-payment-bug` |

---

## ⚠️ 高风险标记场景

以下场景必须在Commit Message中标记 `⚠️ High Risk`：

| 场景 | 示例 |
|------|------|
| 支付相关 | `fix(pay): SAAS-4902-05 修复支付回调\n\n⚠️ High Risk: 金融操作` |
| 提现/钱包 | `feat(wallet): SAAS-4902-10 提现功能\n\n⚠️ High Risk: 金融操作` |
| 全局请求层 | `refactor(http): SAAS-4902-08 alova优化\n\n⚠️ High Risk: 全局请求` |
| 权限管理 | `feat(auth): SAAS-4902-12 角色管理\n\n⚠️ High Risk: 权限配置` |

---

## 🆘 常用命令速查

### 日常开发

```bash
# 查看当前分支
git branch --show-current

# 查看某个任务的所有commit
git log --oneline --grep="SAAS-4902-01"

# 查看父需求下所有子任务的commit
git log --oneline --grep="SAAS-4902"

# 同步最新代码
git pull origin release/1.2.1
```

### 处理冲突

```bash
# 1. 切到主分支拉最新
git checkout release/1.2.1 && git pull

# 2. 切回功能分支rebase
git checkout feature/SAAS-4902-01-order-list
git rebase release/1.2.1

# 3. 解决冲突后继续
git add <conflicted-file>
git rebase --continue

# 4. 强制推送（仅自己的feature分支）
git push --force-with-lease origin feature/SAAS-4902-01-order-list
```

### 撤销Commit

```bash
# 撤销最近的commit（保留修改）
git reset --soft HEAD~1

# 撤销最近的commit（丢弃修改）
git reset --hard HEAD~1

# 修改最近一次的commit message
git commit --amend -m "new message"

# 修改更早的commit（交互式rebase）
git rebase -i HEAD~N
```

### 跳过Hooks检查

```bash
# 跳过pre-push的质量检查
RUN_ESLINT=false RUN_TYPECHECK=false git push

# 跳过commit-msg检查（不推荐）
git commit --no-verify -m "message"
```

---

## 📊 MR/PR Checklist

创建Merge Request前确认：

### 必须项（Blocking）

- [ ] 所有Commit包含Jira编号
- [ ] MR标题格式：`[{PARENT_KEY}] {名称} ({TASK_KEY})`
- [ ] `pnpm lint` 通过
- [ ] `pnpm type-check` 通过
- [ ] 自测Checklist P0项100%通过
- [ ] 高风险代码已标记

### 建议项（Non-blocking）

- [ ] MR描述完整（变更说明、文件清单、自测结果）
- [ ] 已关联Jira任务链接
- [ ] 已通知Reviewers
- [ ] 测试环境已部署

---

## 🔗 相关资源

- **完整工作流文档**: [references/git_workflow.md](./git_workflow.md)
- **标准化提交助手**: `pnpm commit:helper --task SAAS-XXXX-NN`
- **提交追踪工具**: `pnpm commit:tracker report`

---

## 🛠️ 提交助手速查（推荐使用）

### 一键生成标准 Commit Message

```bash
# 交互式（新手友好）
pnpm commit:helper --task SAAS-4902-01

# 命令行模式
pnpm commit:helper \
  --task SAAS-4902-01 --type feat --scope order "实现订单列表页"

# 管道直接提交
pnpm commit:helper --task SAAS-4902-01 "描述" | git commit -F -
```

### 查看团队执行情况

```bash
# 快速查看统计
python .agents/skills/dev-delivery-lifecycle/scripts/commit-tracker.mjs scan --count 100

# 生成完整报告
python .agents/skills/dev-delivery-lifecycle/scripts/commit-tracker.mjs report
```

---

## 💡 最佳实践

### ✅ Do（推荐做法）

1. **频繁提交**: 小步快跑，每个逻辑点一个commit
2. **清晰的message**: 让人一眼看出改了什么、为什么改
3. **及时同步**: 每天开始前 `git pull origin release`
4. **独立分支**: 一个任务一个分支，不要混在一起
5. **合并前自测**: 走完自测Checklist再提交MR

### ❌ Don't（避免做法）

1. **不要在主分支直接开发**
2. **不要一个分支做多个不相关的任务**
3. **不要push未测试的代码**
4. **不要force push公共分支**（除了自己的feature）
5. **不要提交敏感信息**（密码/Token/API Key）

---

*最后更新: 2026-07-25*
*版本: 1.0.0*
