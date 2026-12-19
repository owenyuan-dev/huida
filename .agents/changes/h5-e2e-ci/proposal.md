# Huida E2E 纳入 CI（Proposal）

> 变更标识：`h5-e2e-ci`
> 状态：`READY FOR REVIEW`
> 创建时间：2026-12-19
> 风险等级：中（CI 时长与容器编排）
> 关联计划：`gongzuo/04-project-portfolios/2026-12-18-huida-monoops-fix-plan.md`（后续优化 3）

## 1. 方案

新增 GitHub Actions `e2e-ci`：

- `docker compose up -d --build paradedb redis api gateway web`；
- 等待 `http://127.0.0.1:8088/rag-api/api/v1/health`；
- 写入 CI KB 种子、审批批准/驳回种子；
- 安装 Chromium，运行：
  - `auth.spec.ts`
  - `admin-bff.spec.ts`
  - `approval.spec.ts`
  - `approval-reject.spec.ts`
- 失败上传 Playwright 产物，结束后 `docker compose down -v`。

不运行需要 LLM/真实 LangGraph thread 的 `chat.spec.ts` / `agent-hitl.spec.ts`。

## 2. 验收

- CI YAML 解析通过（7 个 jobs）。
- `docker compose config -q` 通过。
- 对应本地链路已实跑：6 passed / 1 skipped（含 BFF、批准、驳回/补偿）。
