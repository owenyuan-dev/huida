# Huida Web OpenAPI 类型生成（Proposal）

> 变更标识：`h2-openapi-types`
> 状态：`READY FOR REVIEW`
> 创建时间：2026-12-18
> 风险等级：低（新增类型产物与脚本）
> 关联计划：`gongzuo/04-project-portfolios/2026-12-18-huida-monoops-fix-plan.md`（H2.3）

## 1. 方案

- 从 FastAPI `/openapi.json` 生成 `web/src/api/openapi.d.ts`（openapi-typescript 7）。
- 增加脚本：
  `pnpm run api:types`
  （默认从 `http://127.0.0.1:8000/openapi.json` 生成）。
- 生成物仅提供类型，不改现有请求代码；后续逐步用手写 DTO 替换。

## 2. 验收

- `openapi.d.ts` 1789 行，覆盖 health/kbs/chat/agent/channels 等路径。
- `vue-tsc --noEmit` 通过。
- `vite build` 通过。
