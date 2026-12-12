---
name: fullstack-streaming-ai-skill
description: Use when building fullstack AI chat, Generative UI cards, Server-Sent Events (SSE) endpoints, Nginx reverse-proxy streaming configs, human-in-the-loop (HITL) approval resumes, or real-time async task progress bars.
applicable_flavors: [fullstack, react-nextjs, backend-node, backend-python, backend-java]
---

# 全栈 AI 流式传输（SSE / Generative UI）与长任务协议

## 1. 结构化 SSE 事件帧契约（拒绝裸字符串乱拼）

生产级 AI 全栈流式接口统一使用 `Content-Type: text/event-stream; charset=utf-8`，并采用类型化 JSON 事件帧，方便前端同时渲染思考步骤条、引用溯源、动态图表与人工审批卡片：

```text
event: step
data: {"node":"retrieve","status":"running","label":"正在混合检索知识库..."}

event: token
data: {"delta":"根据《售后退款制度》第 3.2 条..."}

event: artifact
data: {"kind":"chart"|"citations"|"approval_card","payload":{...}}

event: error
data: {"code":"UPSTREAM_TIMEOUT","message":"模型响应超时，已切换备用节点重试","recoverable":false}

event: done
data: {"threadId":"th_123","usage":{"inputTokens":820,"outputTokens":310,"latencyMs":1840}}
```

## 2. 前后端与网关三端对齐红线

1. **前端消费端（防粘包截断 + 心跳超时 + 主动中止）**：
   - 网络 chunk 边界不一定对齐 `\n\n` 行边界！`ReadableStream` 循环内必须维护 `buffer` 字符串，按 `\n\n` 切分完整帧并把未结束的残余尾巴留到下一轮拼接，否则大 JSON 事件帧随机报 `JSON.parse` 语法错误！
   - 必须绑定 `AbortController`（用户点“停止生成”、切换会话或组件卸载时调用 `abort()`），并设置首包/心跳无数据超时（如 15s–30s）防挂死转圈。
2. **后端生产端（心跳保活 + 断连即停止损）**：
   - 当首包前需要执行 3–10 秒检索/工具调用时，每 10 秒发送一次 `: ping\n\n` 注释心跳防中间网关空闲断连；
   - 监听客户端断连（Node `req.raw.on('close', ...)` / FastAPI `await request.is_disconnected()`），一旦前端 `abort()`，立即取消上游 LLM 流式请求，严禁后台空跑浪费 Token 预算。
3. **Nginx / 反向代理零缓冲必配项（漏配会导致线上变成“等 10 秒一次性蹦出全文”）**：
   ```nginx
   proxy_http_version 1.1;
   proxy_set_header Connection "";
   proxy_buffering off;
   proxy_cache off;
   chunked_transfer_encoding on;
   proxy_read_timeout 300s;
   add_header X-Accel-Buffering "no"; # 也可由后端响应头直接返回 X-Accel-Buffering: no
   ```

## 3. 同步流式 vs 异步队列的选型边界

- **交互耗时 ≤ 30s 且用户盯屏实时阅读**（对话、单组闪卡/考题流式生成）→ 走 **POST + SSE 流式响应**。
- **后台重处理 > 30s 或用户可能刷新/离开页面**（百页 PDF OCR 解析、长音视频转写、批量评测）→ 必须走 **HTTP `202 Accepted` 秒回 `{ jobId, status: "PENDING" }` + 后台队列（BullMQ / ARQ）+ 状态持久化 + SSE/轮询进度**，确保用户刷新页面后任务不丢、进度无缝续接。
