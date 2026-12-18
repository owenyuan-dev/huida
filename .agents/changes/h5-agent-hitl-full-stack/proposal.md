# Huida 全栈 Agent HITL 恢复冒烟（Proposal）

> 变更标识：`h5-agent-hitl-full-stack`
> 状态：`READY FOR REVIEW`
> 创建时间：2026-12-18
> 风险等级：中（真实 LLM + 数据库写入）
> 关联计划：`gongzuo/04-project-portfolios/2026-12-18-huida-monoops-fix-plan.md`（H5.2）

## 1. 方案

- 新增 `e2e/fixtures/agent-hitl-reset.sql`：把 `ORD-20261205-003` 重置为 `paid`，清理旧审批单。
- 新增 `e2e/agent-hitl.spec.ts`（默认跳过，需 `E2E_FULL_STACK=1`）：
  - admin 进入 Agent 副驾驶；
  - 点击“触发大额退款 HITL”；
  - 等待 HITL 卡片 → 前往审批台 → 审核处理 → 批准；
  - 断言“审批单处理完成/Agent 会话终态回复”。
- 运行前置：gateway 8090 + Python 8002 + MCP 8020 + Vite 8001，Vite 代理指向 8002。

## 2. 验收

- Docker Chromium 全栈用例 1 passed。
- 数据库：审批 `approved`，订单 `refunded`，Agent `/internal/v1/agent/resume` 200 且 `resumed=true`。
