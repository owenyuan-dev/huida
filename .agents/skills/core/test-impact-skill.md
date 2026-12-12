---
name: test-impact-skill
description: Use before QA handoff or release to analyze git diffs across frontend, backend APIs, and database migrations, deriving direct and transitive blast radius plus a prioritized P0/P1/P2 regression test checklist.
applicable_flavors: [uni-app, admin-naive, react-nextjs, backend-node, backend-python, backend-java, database, fullstack]
---

# 提测影响面与回归重点清单规范（Test Impact Analysis）

## 1. 目标与边界
- **核心价值**：不是简单罗列 `git diff` 文件名，而是通过**引用链反查与契约比对**，推导「改了 A 模块 → 波及了未改动的 B 页面/C 接口」的**传递影响面**，给出测试团队可直接执行的 P0/P1/P2 回归范围。
- **职责分离**：准入否决权归 `pre-test-check-skill`；代码缺陷审计归 `code-review-skill`；本技能专注产出**回归测试导航材料**。

## 2. 基线界定三模式

| 模式 | 适用场景 | Diff 提取方式 |
| :--- | :--- | :--- |
| **A. 任务号聚合** | 同一需求跨多次提交或多子分支 | `git log --all --no-merges --grep="<ISSUE-KEY>"` 聚合去重 |
| **B. 分支基线** | 特性分支合并前整包提测 | `git diff $(git merge-base HEAD <target-branch>)..HEAD` |
| **C. Bug 增量重提测** | 修完测试单重提，防全量重复回归 | 仅扫描本次修复提交，首部单列「本次新增影响」段 |

> 排除噪声：锁文件（`pnpm-lock.yaml` / `uv.lock`）与纯自动生成物归入“低关注折叠项”，不稀释 P0 重点。

## 3. 五步推导法

1. **分域归类**：按 `DB 迁移 / 后端 Service & Queue / API 契约 / 前端状态 & Hooks / UI 页面 / 基础设施配置` 分组，代码语义与 commit type 双重核对。
2. **契约与 Schema 变更提取**：列出新增/变更的 HTTP 接口（路径、方法、入参/响应字段变化）、异步队列 Payload 变化、数据库表/索引迁移；无变化须显式注明「无接口与表结构变更」。
3. **传递影响反查（核心）**：对被修改的公共组件、Hooks、共享契约、后端通用 Service 做全仓 `grep` 引用反查，列出自身未改但受波及的上游消费方。
4. **高风险与多端标注**：命中认证、支付/配额、多租户隔离、并发锁或跨端条件编译（小程序/App/鸿蒙/SSR）时单独高亮。
5. **生成六段清单**：`① 修改概览` → `② 分域改动表` → `③ 接口与表结构变化` → `④ 直接与传递影响面` → `⑤ P0/P1/P2 必测用例建议` → `⑥ 风险与未覆盖声明`。
