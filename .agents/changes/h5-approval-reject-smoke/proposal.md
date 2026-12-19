# Huida 审批驳回与补偿冒烟（Proposal）

> 变更标识：`h5-approval-reject-smoke`
> 状态：`READY FOR REVIEW`
> 创建时间：2026-12-19
> 风险等级：中（会修改本地订单/审批数据）
> 关联计划：`gongzuo/04-project-portfolios/2026-12-18-huida-monoops-fix-plan.md`（后续优化 2）

## 1. 方案

- 新增 `e2e/fixtures/approval-reject-seed.sql`：把 `ORD-20261210-006` 重置为 `refund_pending` 并插入 pending 审批单。
- 新增 `e2e/approval-reject.spec.ts`：
  - admin 打开审批台 → 审核处理 → 驳回申请 → 二次确认；
  - 断言“已驳回”；
  - 点击“重放 Agent 会话恢复（幂等补偿）”，断言补偿成功提示。
- 使用独立订单，避免与 `ORD-20261205-003` 的批准用例并发冲突。

## 2. 验收

- Docker Chromium：1 passed。
- 数据库：审批 `rejected`，订单恢复 `paid`。
