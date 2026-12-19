# huida-api-convergence — Tasks

## H2.1 SSE 单一实现

- [x] 新增 `web/src/lib/sse.ts`
- [x] `api/rag.ts` 改用 `consumeSse`
- [x] `api/agent.ts` 改用 `consumeSse`
- [x] 保留事件映射与错误回调语义

## H2.2 HTTP 工具收敛

- [x] 新增 `web/src/lib/http.ts`
- [x] 统一凭据头/网关 Authorization
- [x] 统一错误详情解析
- [x] `rag.ts` / `agent.ts` 复用

## 验收

- [x] `rg "getReader" web/src` 仅 `lib/sse.ts`
- [x] `vue-tsc --noEmit`
- [x] `vite build`
- [x] 网关 `/chat/stream` 冒烟（沿用 H1 网关验证结果）

## 验证补充

- SSE 分片单测（Node 临时脚本）：跨 chunk 与 UTF-8 多字节中文均正确解析为 status/delta/done。
- 网关 `/chat/stream` 冒烟沿用 H1 验证结果。
