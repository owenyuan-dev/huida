# SSRF 防护与 SSE 连接安全

> 适用于任何接受外部 URL、Webhook 回调或向客户端推送流式事件的服务端。

## 1. SSRF 抓取前校验（按顺序执行）

攻击目标：云元数据（`169.254.169.254` / `fd00:ec2::254`）、回环与私网（`127/8`、`10/8`、`172.16/12`、`192.168/16`、`::1`、`fc00::/7`）、内网组件与 302 重定向绕过。

1. 只允许 `http:` / `https:`；禁止 `file:`、`gopher:`、`data:`。
2. 解析主机名全部 A/AAAA 记录，任一地址落在私网/回环/元数据段即拒绝。
3. 在**实际连接 IP**上做校验防 DNS Rebinding，连接后复核对端 IP。
4. 手动跟随重定向，每一跳重跑 1–3，限制最大跳数（≤3）。
5. 限制响应大小（`Content-Length` + 实际流读取双重上限，建议 5MB）与超时（10–15s）。
6. 不转发用户 Cookie / Authorization；使用独立 UA 与最小请求头。

## 2. SSE 流式连接安全与纪律

必备响应头：
```text
Content-Type: text/event-stream; charset=utf-8
Cache-Control: no-cache, no-transform
Connection: keep-alive
X-Accel-Buffering: no
```

服务端红线：
1. **15s 心跳**：定时发送注释帧 `: ping` 防代理空闲断连。
2. **断连止损**：监听客户端 `close` / abort 信号，1s 内退订订阅、清定时器、中止上游推理与计费。
3. **终态即关**：资源已处终态时直接吐终态帧并关闭连接，不挂长连接。
4. **结构化事件帧**：统一 `event:` + JSON `data:`（带 `seq`/`eventId` 便于重连去重）。
5. **背压防爆内存**：客户端消费慢时丢弃非关键中间进度帧，只保留终态，严禁无限缓冲排队。
6. **反向代理配置**：必须禁用代理缓冲（`proxy_buffering off`）并放宽读超时。
