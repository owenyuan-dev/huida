---
name: git-delivery
description: "Git 提交、PR 拆分、分支合并、安全回滚与发版打标精简红线。执行 commit、创建 PR/MR、合并发布分支或测试环境重置前参考。触发词：commit、提交信息、PR、MR、合并分支、tag、回滚。"
metadata:
  applicable_flavors: "all"
---

# Git Delivery（提交、合并与发布红线）

> 聚焦不可妥协的协作红线，不复述基础 Git 语法。

## 1. 原子提交纪律

- **一提交一件事**：禁止把功能代码、无关格式化与大重构混在同一个 commit 里。
- **Conventional Commits**：`<type>(<scope>): <简明中文或英文目的>`（`feat` / `fix` / `refactor` / `test` / `docs` / `chore` / `perf`）；正文中仅说明 **Why / 影响面 / 破坏性说明**。
- **提交前自检**：确认无未跟踪临时文件、无调试日志、无 `.env` / 密钥 / 生成物手改残留。

## 2. PR / MR 拆分与说明标准

- 单个 PR 建议聚焦单一垂直切片（核心改动尽量 ≤ 400 行逻辑代码；大需求按契约 → 后端 → 前端拆串行 PR）。
- PR 描述必填：**变更目的 / 改动摘要 / 验证命令与结果 / High Risk 与人工复核重点 / 回滚说明**（模板见 `.agents/templates/pr-template.md`）。

## 3. 合并与分支安全红线

- **严禁破坏性覆盖共享分支**：禁止对 `main` / `release/*` 执行 `git push --force` 或未经确认的 `git reset --hard`。
- **发版合并与打标**：合并前先拉取最新目标分支并复跑门禁；打语义化版本 Tag（`vX.Y.Z`）并保留清晰 Release Notes。
- **测试分支重置**：仅在目标测试分支确认为纯集成分支且经用户确认后，按主干基线重建；绝不顺手丢弃未合入的特性提交。

## 4. 回滚优先原则

- 线上已合入主干的缺陷优先使用 **`git revert <commit>`** 保留可审计历史，禁止改写主干提交历史。
- 涉及数据库迁移的回滚必须核对是否包含不可逆 DDL，优先通过向前修复或兼容降级止血。
