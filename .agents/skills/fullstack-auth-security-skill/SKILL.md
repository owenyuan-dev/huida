---
name: fullstack-auth-security-skill
description: Use when implementing authentication (JWT access/refresh rotation, OAuth), RBAC/multi-tenant row isolation, file uploads, URL fetching, or Stripe/WeChat/WeCom payment and messaging webhooks across frontend and backend.
metadata:
  applicable_flavors: "fullstack,react-nextjs,backend-node,backend-python,backend-java"
---

# 全栈认证、多租户防越权与高危安全规范

## 1. 双 Token 无感刷新与吊销闭环

1. **生命周期分离与原子消费**：`Access Token` 保持短效（15–30 分钟），`Refresh Token`（7–30 天）优先通过 `HttpOnly + Secure + SameSite=Lax` Cookie 传递；轮换时必须用 **Redis `SET key 1 NX EX ttl` 原子占坑**消费旧 `jti`（禁止先 `GET` 再 `SET` 的非原子检查），防止并发刷新重放与双花，并支持主动踢下线与改密后全局吊销。
2. **前端并发 401 单飞刷新锁（Single-Flight Refresh）**：
   - 当页面同时发出 5 个接口且 Access Token 刚好过期时，前端拦截器必须用**同一个共享刷新 Promise 队列**挂起其余 4 个请求，只调 1 次 `/auth/refresh`；否则并发调 5 次轮换接口会触发后端 Refresh Token 重放告警导致用户被误踢登出！
3. **刷新接口白名单隔离**：`/auth/login` 与 `/auth/refresh` 本身遇到 401 时必须直接抛错清理会话并跳登录页，严禁再次进入自动刷新死循环。

## 2. 零信任多租户与防水平越权（Anti-IDOR 铁律）

- **绝不信任客户端传来的 `userId` / `tenantId`**：
  - ❌ 严重漏洞：`DELETE /api/notes/:id` 后端只写 `WHERE id = :id`，或直接取 `req.body.userId` 查数据（攻击者改个 ID 就能删别人笔记、查友商租户订单！）。
  - ✅ 强制规范：`currentUserId` 与 `currentTenantId` **只能从服务端验签后的鉴权上下文（JWT / Session）提取**，所有单条读、改、删 SQL / ORM 查询必须同时带上归属条件：`WHERE id = :id AND user_id = :currentUserId`（多租户：`AND tenant_id = :currentTenantId`）。

## 3. 第三方 Webhook（Stripe / 微信支付 / 企微 / 抖店）三道锁

1. **原始请求体验签（Raw Body HMAC）**：必须保留未经过 JSON 解析重排的原始字节流（`rawBody`）配合官方 SDK / `hmac.compare_digest` 校验签名与时间戳窗口（防伪造与重放）。
2. **事件表唯一键幂等**：在同一个数据库事务中先 `INSERT INTO payment_events (provider_event_id, ...)`，利用唯一索引拦截网络重试重复推送；若报唯一键冲突则直接返回 `200 OK` 告知上游停止重推。
3. **快收异步办**：Webhook 路由校验落库后必须在 **2–3 秒内返回 `200`**，耗时后续动作（发邮件、调 AI、生成发票）异步推入队列，防上游超时反复重推。

## 4. 外部 URL 抓取防 SSRF
- 凡支持“用户输入网页 URL 提取正文”（如粘贴链接解析）的功能，服务端发起 `fetch` 前必须解析目标域名 DNS，**严禁请求回环地址（`127.0.0.0/8` / `::1`）、云厂商元数据地址（`169.254.169.254` / 阿里云 `100.100.100.200` 与 RFC 6598 CGNAT `100.64.0.0/10`）、内网私有网段（`10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`）与 IPv6 内网/链路本地段（`fc00::/7`, `fe80::/10`, `::ffff:0:0/96` 映射 IPv4）**；
- 必须对 **3xx 重定向每一跳重新校验 SSRF**，且按**流式分块累计字节上限**截断响应体（不能只信任易被伪造或省略的 `Content-Length` 头）。

## 参考

- `references/api-client-patterns.md` — 双 Token、单飞 401 刷新、SSE 跨 chunk 帧解析与错误契约。
