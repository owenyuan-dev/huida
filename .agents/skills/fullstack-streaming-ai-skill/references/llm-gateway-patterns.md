# LLM 网关：超时、降级与结构化输出

> 适用于多模型、多供应商的 AI 后端。目标：供应商故障时不拖垮请求，成本与延迟可观测。

## 1. 统一接口

```ts
interface LlmGateway {
  generate(input: LlmInput): Promise<LlmResult>;
  stream(input: LlmInput, signal: AbortSignal): AsyncIterable<LlmDelta>;
  generateStructured<T>(input: LlmInput, schema: Schema<T>): Promise<T>;
  streamStructured<T>(input: LlmInput, schema: Schema<T>, signal: AbortSignal): AsyncIterable<Partial<T>>;
}
```

业务代码只依赖该接口，不直接 import 某家 SDK。

## 2. 超时与降级

- 每次调用设置硬超时（如 20–30s），用 `AbortSignal.timeout` 或组合 signal。
- 主模型失败时按错误类型决定是否降级：
  - 可降级：`429`、`5xx`、超时、连接错误
  - 不降级：`400` 参数错误、schema 校验失败、内容安全拒绝（避免掩盖问题）
- 只降级一次，记录 `primary -> fallback` 与原因。
- 流式已输出部分内容后失败：不要静默重放，向客户端发 `error` 帧并结束。

## 3. 结构化输出与状态图编排

1. 用 schema 约束输出（Zod/JSON Schema），不要靠提示词“请返回 JSON”；在 Node AI SDK 中优先使用类型化结构输出接口（`streamText` / `generateObject` + Zod），解析失败允许一次修复重试；仍失败返回可读错误，不把原始模型文本直接透传。
2. 流式结构化输出要逐块校验可合并性，最终整体再校验一次。
3. 多步 Agent 状态图（LangGraph.js / LangGraph Python）必须配置 `recursionLimit`、单节点超时与持久化 Checkpointer（如 `PostgresSaver`），并用 `(tenantId, threadId)` 隔离会话状态。

## 4. 成本与日志

- 记录：模型、输入/输出 token、耗时、是否降级、`requestId`。
- 不记录：API Key、完整 Prompt（可记录 hash/长度）、用户敏感内容。
- 与配额/限流联动：失败降级也要计费口径明确（通常按实际供应商消耗）。

## 5. 验收

- [ ] 主模型 429/超时自动切备模型并成功返回
- [ ] 400/schema 错误不触发降级
- [ ] 流式取消后上游请求在 1s 内中止
- [ ] 日志无密钥、无完整 Prompt
- [ ] 结构化输出非法时只重试一次
