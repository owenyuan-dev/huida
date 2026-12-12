---
name: git-test-reset
description: test 分支提测重置（reset --hard 非 merge）/多迭代接力切换/bug 修复后重新提测/hotfix 回流后重测，含 force-with-lease 高危 checklist 与 AI 对比基准。触发：提测、reset test、test 分支、接力提测、重新提测
freedom: low
---

# Git Test Reset Skill

## 1. Skill 目标

本 Skill 用于规范 AI 参与 `test` 分支的提测操作。`test` 是 SaaS 项目「最新提测代码」的**唯一基准**，供 AI 自动分析 bug、对比代码。AI 必须严格按 `reset --hard` 重置 `test`，**不得直接提交、不得 merge**。

关联文档（分支模型单一事实源）：

- 项目 Git 分支规范（模板默认见 dev-delivery-lifecycle/references/git_workflow.md，接入项目可替换为本项目规范文档）
- `.agents/skills/core/git-mr-skill.md` — 分支命名 / MR 描述
- `.agents/skills/core/git-release-merge-skill.md` — 生产分支合并发布（接力步骤①上线侧）
- `.agents/skills/core/release-skill.md` — 发布检查层

## 2. 适用场景

- 整迭代提测（`sprint/* → test` reset）。
- 单需求提测（`feature/* → test` reset，仅特殊验证）。
- 多迭代接力日的 `test` 切换（上线 A → 同步 B → reset test 指向 B）。
- bug 修复后重新提测（`fix/* → sprint/* → test` reset）。
- hotfix 回流后重新提测（`prod/* → 活跃 sprint/* → test` reset）。
- 项目首次初始化 `test` 分支（全生命周期仅一次）。

### 不适用

- commit message → `git-commit-skill.md`
- 分支命名 / MR 描述 / Review 响应 → `git-mr-skill.md`
- 生产发布合并 / 打 tag → `git-release-merge-skill.md`
- 发布前 / 后检查 → `release-skill.md`

## 3. 三条铁律

1. **禁止直接往 `test` 提交代码**。`test` 只是「快照指针」，真正的代码永远在迭代分支（`sprint/*`）维护。
2. **提测一律用 `git reset --hard`，不是 merge**。merge 会产生合入痕迹、污染 test 历史，破坏 AI 对比准确性；reset 让 test 与迭代分支严格一致。
3. **`test` 每次提测都会被重置指向当前迭代分支**。重置前若需要留存旧版本，先打 tag 或记录 commit，不要依赖 test 自身历史。

## 4. 首次初始化 test（项目唯一一次）

`test` 是固定短名分支，项目生命周期内**只创建一次**，之后所有提测都是 reset：

```bash
# 从首个迭代分支（或基线）创建 test
git checkout sprint/v1.2
git checkout -b test
git push -u origin test
```

> 此后禁止再用 `git checkout -b test` / `git branch test`。日常提测一律走第 5 节 reset 流程。

## 5. 日常提测 reset

### 5.1 整迭代提测（推荐）

AI 对比基准是整迭代，统一按 `sprint/*` reset：

```bash
git checkout test
git fetch origin
git reset --hard origin/sprint/v1.2     # 强制重置为当前迭代分支
git push --force-with-lease origin test  # 推送，使远端 test 与迭代一致
```

### 5.2 单需求提测（仅特殊验证）

```bash
git checkout test
git fetch origin
git reset --hard origin/feature/v1.2/PROJ-123-user-login
git push --force-with-lease origin test
```

> ⚠ 单需求提测会覆盖 test 为单个 feature，后续整体提测需重新 reset 回 `sprint/*`。如无特殊原因，统一按迭代提测。

### 5.3 `--force-with-lease` 高危 checklist（强制）

`reset --hard` + `push --force` 是**高危操作**，执行前 AI 必须逐项确认：

```text
[ ] 已确认当前提测迭代分支名（sprint/vx.y 或 sprint/日期），不得搞错迭代
[ ] reset 前查看 test 当前指向：git log --oneline -5 origin/test（fetch 后的远端最新，即将被覆盖的状态；本地 test 可能滞后）
[ ] 若 test 当前指向需留存，已先打 tag：git tag test-backup-<日期> origin/test
[ ] 使用 --force-with-lease 而非 --force（避免覆盖他人对 test 的更新）
[ ] reset 目标是 origin/<迭代分支>（远端最新），不是本地可能过期的分支
[ ] 推送后校验：git log --oneline -1 origin/test 应指向迭代分支最新 commit
[ ] 提测说明已标注 test 对应的 commit / sprint 分支名（供 AI 精确比对）
```

> 🚫 **禁止 `git push --force`（无 -lease）**。`--force-with-lease` 在远端被他人更新时会拒绝推送，是唯一安全的强推方式。

## 6. 多迭代接力（核心场景）

> 同一天完成「上线迭代 A + 提测迭代 B」。**顺序执行，绝不能颠倒**：先发布 A，再让 B 同步线上补丁，最后把 test 重置指向 B。

### 6.1 三步顺序红线

```text
步骤①  上线 A：sprint/A → prod/vx.y（新建发布分支）+ 打 tag
步骤②  同步 B：sprint/B merge prod/vx.y（B 拿到 A 的最终代码）
步骤③  提测 B：test reset --hard → sprint/B
```

### 6.2 步骤③ 提测 B（本 Skill 负责）

```bash
git checkout test
git fetch origin
git reset --hard origin/sprint/20260820   # test 正式切换到 B
git push --force-with-lease origin test
```

步骤①② 的命令见 `git-release-merge-skill.md`（发布侧）与根规范 §6.3。

> ⚠ 顺序颠倒的后果：
> - 颠倒①②（B 先同步再上线 A）：B 拿不到 A 的最终代码。
> - 颠倒②③（先 reset test 再同步 B）：test 覆盖 B 时把 A 的修复丢掉。
> - reset test 必须是最后一步，确保 test 一次只代表一个迭代（B）。

## 7. bug 修复后重新提测

测试阶段 bug 修复后，代码先进迭代分支，再 reset test 重新提测：

```text
fix/v1.2/PROJ-125-xxx → sprint/v1.2（合回迭代）
sprint/v1.2 → test（reset --hard，重新提测）
```

```bash
# 1. fix 合回 sprint（由 git-mr / MR 流程完成，不在本 skill 范围）
# 2. sprint 最新后，reset test
git checkout test
git fetch origin
git reset --hard origin/sprint/v1.2
git push --force-with-lease origin test
```

禁止直接在 `test` 上修 bug。

## 8. hotfix 回流后重新提测

线上 hotfix 合回 `prod/*` 后，必须先回流到所有活跃 `sprint/*`，再由活跃 `sprint/*` reset `test` 重新提测：

```text
hotfix/* → prod/v1.2（hotfix 合回生产）
prod/v1.2 → 活跃 sprint/*（回流）
活跃 sprint/* → test（reset 重新提测）
```

```bash
# 假设迭代 v1.3 正在提测，需把 hotfix 同步进来
git checkout sprint/v1.3
git pull origin sprint/v1.3
git merge --no-ff prod/v1.2          # 回流 hotfix
git push origin sprint/v1.3

# 回流后 reset test
git checkout test
git fetch origin
git reset --hard origin/sprint/v1.3
git push --force-with-lease origin test
```

> hotfix 合回 prod + 打补丁 tag 的命令见 `git-release-merge-skill.md` §6。

## 9. AI 对比基准约定

- AI 基于 `test` 与迭代分支 / 上次提测点做 diff，定位问题、生成 bug 对比报告。
- 提测时请在提测说明中标注 `test` 当前的 commit 或对应 `sprint/xxxx`。
- 常用对比命令：

```bash
git log --oneline test..sprint/v1.2   # 当前提测相对上次的增量
git diff --stat <基线> test            # 文件级差异
git bisect start                       # 二分定位 first bad commit
git bisect bad test
git bisect good v1.1.0
```

## 10. 输出格式

AI 执行提测操作时的输出：

```md
## 提测操作

- 来源迭代分支：sprint/v1.2
- 目标：test（reset --hard）
- test 原 commit：<旧 commit>
- test 新 commit：<新 commit>

## Validation

- [ ] 迭代分支名正确
- [ ] reset 前已查看 test 原指向
- [ ] 使用 --force-with-lease
- [ ] 推送后校验 origin/test 指向
- [ ] 提测说明已标注 test commit / sprint
```

## 11. 检查清单

```text
[ ] 来源分支是 sprint/*（整迭代）或 feature/*（单需求，仅特殊验证）
[ ] reset 目标是 origin/<来源分支>（远端最新）
[ ] 使用 --force-with-lease，禁用 --force
[ ] reset 前确认当前提测迭代，不搞错迭代
[ ] 旧 test 若需留存已打 tag
[ ] 接力场景顺序正确（上线 A → 同步 B → reset test）
[ ] bug 修复后已先合回 sprint 再 reset test
[ ] hotfix 回流后已先同步活跃 sprint 再 reset test
[ ] 提测说明标注 test commit / sprint 分支名
```

## 12. 禁止事项

- 禁止直接往 `test` 提交代码（`git commit` 到 test）。
- 禁止用 `git merge` 代替 `git reset --hard` 提测。
- 禁止使用 `git push --force`（无 `-with-lease`）。
- 禁止从 `test` 创建任何分支。
- 禁止把 `test` 当作生产发布来源或发布范围依据。
- 禁止项目首次初始化后再次 `git checkout -b test`。
- 禁止多迭代接力时颠倒顺序（必须先上线 A → 同步 B → reset test）。
- 禁止 bug / hotfix 修复后不经过 sprint 直接动 test。
