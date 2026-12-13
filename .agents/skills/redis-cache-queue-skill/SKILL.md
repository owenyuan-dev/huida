---
name: redis-cache-queue-skill
description: Use when implementing Redis caching, atomic Lua rate limiters, distributed locks, idempotency deduplication, or Redis-backed async job queues (BullMQ, ARQ, Celery).
metadata:
  applicable_flavors: "database,backend-node,backend-python,backend-java,fullstack"
---

# Redis 缓存、原子限流与异步队列工程规范

## 1. Key 命名与内存安全红线

- **强制命名空间前缀**：`<app>:<domain>:<entity>:<id>`（如 `<app>:quota:chat:u_123`），禁止无前缀裸 Key 导致多服务同实例冲突。
- **无 TTL 不写缓存**：除显式持久队列外，所有缓存、锁、限流计数必须设过期时间（TTL）；严禁在生产代码调用 `KEYS *`（必须用 `SCAN` 或精确 Key 访问）以及存入 > 100KB 的 BigKey。

## 2. 多步状态操作必须使用 Lua 保证原子性

- ❌ **经典反模式（严禁出现）**：
  ```ts
  const count = await redis.incr(key);
  if (count === 1) await redis.expire(key, ttl); // 进程在此行前崩溃 → key 永不过期，用户被永久封死！
  ```
- ✅ **正确做法**：凡涉及“读后写 / 自增并设过期 / 令牌桶扣减 / 比较归属再删锁”，**一律封装为单条 Redis Lua 脚本（`EVAL`）或带 `NX EX` 原子参数的单命令**。
- **分布式锁释放铁律**：加锁用 `SET lockKey requestUuid NX PX 10000`；解锁必须用 Lua 校验 `redis.call("GET", KEYS[1]) == ARGV[1]` 后再 `DEL`，严禁无校验直接 `DEL` 误删他人刚获取的锁。

## 3. 缓存三大异常防护与 AI 语义缓存

1. **缓存穿透（查不存在的数据直击 DB）**：接口层先拦非法 ID；对确认不存在的 Key 缓存短 TTL 空标记（`NULL_SENTINEL`，30–60s）。
2. **缓存击穿（热点 Key 过期瞬间万级并发打穿）**：热点配置/字典加互斥锁重建或采用“逻辑过期 + 后台异步刷新”。
3. **缓存雪崩（大批 Key 同一秒集中失效）**：批量写入缓存时在基础 TTL 上叠加 `±10%~20%` 随机抖动秒数。
4. **AI 缓存权限隔离**：对 LLM / RAG 做精确或语义缓存时，缓存 Key / 向量过滤条件**必须拼入 `tenant_id` 与知识库权限集哈希**，严防跨租户串答泄密！

## 4. 异步消息队列规范（BullMQ / Celery / ARQ）

- **Payload 极简原则**：队列消息只传业务主键与必要元数据（`{ contentId, userId, attempt }`），**严禁把几 MB 的文件 Buffer 或超长全文塞进 Redis Job Payload**（大文件先存 OSS/本地盘，Worker 按 `storageKey` 流式读取）。
- **消费端必保幂等**：队列天然是 *At-Least-Once*（至少投递一次），Worker 重试时可能重复执行同一 `contentId`，落库前必须检查状态机或使用 `UPSERT` 幂等写入。
- **重试、并发与死信治理**：
  - 区分**可重试瞬态错误**（网络超时、LLM 429/503 → 指数退避重试 3 次）与**不可重试业务错误**（文件损坏、参数非法 → 直接置为 `FAILED` 写明 `ingestError`，不浪费重试配额）；
  - 显式配置 Worker `concurrency` 与 `removeOnComplete / removeOnFail` 保留上限，防历史已完成 Job 撑爆 Redis 内存。
