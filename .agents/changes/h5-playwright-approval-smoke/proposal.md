# Huida 审批台 Playwright 冒烟（Proposal）

> 变更标识：`h5-playwright-approval-smoke`
> 状态：`READY FOR REVIEW`
> 创建时间：2026-12-18
> 风险等级：低（E2E）
> 关联计划：`gongzuo/04-project-portfolios/2026-12-18-huida-monoops-fix-plan.md`（H5.2）

## 1. 方案

- 新增 `e2e/approval.spec.ts`：admin 登录后直接进入 `/agent/approvals`，断言审批工作台标题渲染。
- 使用 Docker Chromium 实跑。

## 2. 环境说明

本机 `kbqa` 数据库缺少 `orders/approval_tasks` 业务表，无法真实触发 Agent HITL 与审批落库。因此本用例覆盖“登录 → 审批路由 → 页面渲染”，真实 HITL 数据链路需在初始化业务 schema 后补测。

## 3. 验收

- 4 条 E2E（admin 菜单 / staff 菜单 / 问答引用 / 审批台）全部通过。
