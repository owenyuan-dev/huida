# API Client：双 Token、单飞刷新与 SSE 帧解析

> 适用于 Web / Admin / Mobile 共用同一后端契约的跨端 SDK。

## 1. 双 Token 模式

| 客户端 | Access Token | Refresh Token |
| --- | --- | --- |
| Web | `HttpOnly; Secure; SameSite=Lax` Cookie | 同站 Cookie |
| Mobile / 第三方 | `Authorization: Bearer` | 安全存储 + 显式刷新 |

服务端同时接受两种凭证；客户端只负责携带，不把 Refresh Token 暴露给 JS（Web）。

## 2. 单飞刷新（Single-Flight Refresh）

问题：并发 5 个请求同时 401，若各自刷新会触发 Refresh Token 轮换重放，用户被踢下线。

状态机：

```text
refreshPromise = null

on401(request):
  if refreshPromise == null:
    refreshPromise = refresh().finally(() => refreshPromise = null)
  await refreshPromise
  if refresh 成功: retry request once
  else: clear session -> redirect login
```

红线：

- **只重试一次**；重试后仍 401 直接登出，禁止刷新死循环。
- `/auth/login`、`/auth/refresh` 本身 401 不走刷新。
- 刷新失败要清理本地会话并广播一次 `onUnauthorized`（多标签页只跳一次）。

## 3. SSE 跨 chunk 解析

网络 chunk 不按帧边界到达，必须在客户端维护 buffer：

```text
buffer += decoder.decode(chunk, { stream: true })
blocks = buffer.split("\n\n")
buffer = blocks.pop()
for block in blocks:
  parse event: / data: lines (支持多行 data)
  dispatch(event, data)
```

细节：

- 统一 `\r\n` → `\n`。
- 支持一行多个 `data:` 拼接为 `\n`。
- 结束时 flush 剩余 buffer。
- 解析失败只丢弃当前帧并记录，不中断整个流。
- `AbortController` 取消时停止读取并释放 reader。

## 4. 错误契约

- 非 2xx 解析统一错误体：`{ code, message, requestId? }`。
- 客户端抛出带 `status/code/requestId` 的错误类型，UI 可据 `code` 做差异化提示。
- 日志只记录 `requestId` 与状态码，不打印 Authorization/Cookie。

## 5. 验收

- [ ] 并发 5 个 401 只触发 1 次 refresh
- [ ] refresh 失败只跳转登录一次
- [ ] SSE 在 1 字节/慢 chunk 下仍能正确拼帧
- [ ] 取消流后无 reader/定时器泄漏
