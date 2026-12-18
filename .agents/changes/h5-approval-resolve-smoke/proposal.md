# Huida 审批批准闭环冒烟（Proposal）

> 变更标识：`h5-approval-resolve-smoke`
> 状态：`READY FOR REVIEW`
> 创建时间：2026-12-18
> 风险等级：中（会修改本地订单与审批数据）
> 关联计划：`gongzuo/04-project-portfolios/2026-12-18-huida-monoops-fix-plan.md`（H5.2）

## 1. 方案

- `approval-seed.sql` 改为始终把 `ORD-20261205-003` 重置为 `refund_pending`，并清理旧审批单。
- 新增 E2E：admin 打开审批台 → 审核处理 → 批准退款 → 二次确认 → 断言“订单状态已落库/处理完成”。
- 本机 `kbqa` 已执行 `agent_biz_schema.sql`，具备 `orders/approval_tasks`。

## 2. 验收

- Docker Chromium 5 条 E2E 全部通过。
- 数据库复核：审批单 `approved`，订单状态 `refunded`、`previous_status=paid`。
- Agent 恢复按设计返回 `degraded`（无真实 LangGraph thread），可通过 retry-resume 补偿。
