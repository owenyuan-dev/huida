# Huida Web 接口层收敛（Proposal）

> 变更标识：`huida-api-convergence`
> 状态：`IN PROGRESS`
> 创建时间：2026-12-18
> 风险等级：中（流式问答与 Agent SSE）
> 关联计划：`gongzuo/04-project-portfolios/2026-12-18-huida-monoops-fix-plan.md`（H2）

## 1. 背景

- `api/rag.ts` 与 `api/agent.ts` 各有一份 SSE 帧解析与读取循环。
- 两处各自解析错误响应，错误文案与字段优先级不一致。
- 网关鉴权头与直连凭据头在多个函数中重复拼装。

## 2. 目标

1. 新增 `web/src/lib/sse.ts`：统一 SSE 帧解析与流读取。
2. 新增 `web/src/lib/http.ts`：统一凭据头、网关 Authorization、错误详情解析与 JSON 请求。
3. `rag.ts` / `agent.ts` 改为复用以上工具，事件映射与业务回调保持不变。

## 3. 非目标

- 不改 SSE 协议、事件名与后端接口。
- 不引入 OpenAPI 代码生成（后续单独变更）。
- 不合并 Web 与 Widget 的 Markdown 净化（构建上下文不同）。

## 4. 验收

- `rg "getReader" web/src` 仅剩 `lib/sse.ts` 一处。
- 问答流式、Agent 流式、知识库列表、检索调试行为不变。
- `vue-tsc`、`vite build` 通过。
- 网关 `/chat/stream` 冒烟返回 status/citations。
