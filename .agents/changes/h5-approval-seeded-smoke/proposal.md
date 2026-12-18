# Huida 审批台种子数据冒烟（Proposal）

> 变更标识：`h5-approval-seeded-smoke`
> 状态：`READY FOR REVIEW`
> 创建时间：2026-12-18
> 风险等级：低（本地 E2E 数据）
> 关联计划：`gongzuo/04-project-portfolios/2026-12-18-huida-monoops-fix-plan.md`（H5.2）

## 1. 方案

- 新增 `web/e2e/fixtures/approval-seed.sql`：
  - 清理 `ORD-20261205-003` 的 pending 审批单；
  - 插入一条 pending `refund_order` 审批单。
- `e2e/approval.spec.ts` 断言：
  - 审批列表出现 `ORD-20261205-003`；
  - 点击“审核处理”打开“审批复核 #1”抽屉；
  - 出现“批准退款并恢复会话”按钮。
- 本地 `kbqa` 已执行官方 `agent_biz_schema.sql` 初始化业务表与演示订单。

## 2. 验收

- Docker Chromium 4 条 E2E 全部通过。
