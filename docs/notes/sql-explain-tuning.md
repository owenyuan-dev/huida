# Huida v2 PostgreSQL 索引与悲观锁 `EXPLAIN (ANALYZE, BUFFERS)` 调优笔记

> **对应任务**：Phase 1 — `T1.5`（单企业内网私有化架构 · Java 独占写事务 + Python 只读分析）
> **关联 Schema**：[src/huida/db/schema.sql](../../src/huida/db/schema.sql)、[src/huida/db/agent_biz_schema.sql](../../src/huida/db/agent_biz_schema.sql)

---

## 1. 核心高频 SQL 与复合索引映射

| 业务场景 | 责任服务 | 核心查询/锁定模式 | 对应复合索引 |
| :--- | :--- | :--- | :--- |
| **按部门查最近订单报表（Text2SQL）** | Python (`readonly_analyst`) | `WHERE department_code = ANY(...) ORDER BY created_at DESC LIMIT 100` | `idx_orders_dept_created (department_code, created_at DESC)` |
| **按部门查待处理/退款中订单** | Java / Python | `WHERE department_code = 'ops_dept' AND status = 'refund_pending'` | `idx_orders_dept_status (department_code, status)` |
| **订单退款并发悲观行锁** | Java (`RefundService`) | `SELECT ... FROM orders WHERE order_no = $1 FOR UPDATE` | `orders_order_no_key`（`UNIQUE(order_no)` 唯一索引精确点查，仅锁单行） |
| **审批台待审批工单分页** | Java (`BizRepository`) | `WHERE department_code IN (...) AND status = 'pending' ORDER BY created_at DESC LIMIT 50` | `idx_approval_tasks_dept_status (department_code, status, created_at DESC)` |
| **防并发重复创建待审批单（物理兜底）** | Java + PG 约束 | `INSERT INTO approval_tasks (...)` | `uq_approval_pending_target ON approval_tasks (action_type, target_ref) WHERE status = 'pending'` |
| **RAG 知识库文档密级前置硬过滤** | Python (`DatabaseRepository`) | `JOIN documents d ON d.id = c.doc_id WHERE c.kb_id = ANY($1) AND d.security_level <= $2` | `idx_documents_kb_security (kb_id, security_level)` + `idx_child_chunks_embedding_hnsw` |

---

## 2. `EXPLAIN (ANALYZE, BUFFERS)` 复现与验证脚本

启动 ParadeDB（`docker compose -f infra/docker-compose.yml up -d --wait`）并初始化 Schema 后，可直接执行以下脚本压入 10 万行合成订单验证索引收益：

```sql
-- 1) 构造 10 万条跨部门订单压测样本（仅限本地压测库，勿在生产库执行）
INSERT INTO orders (order_no, department_code, customer_name, channel, product_id, quantity, total_amount, status, created_at)
SELECT
    'ORD-BENCH-' || g,
    (ARRAY['ops_dept','rd_dept','finance_dept'])[1 + (g % 3)],
    '客户-' || g,
    (ARRAY['wecom','miniapp','app_harmony','enterprise_portal'])[1 + (g % 4)],
    (SELECT id FROM products ORDER BY id LIMIT 1),
    1 + (g % 5),
    ROUND((50 + (random() * 500))::numeric, 2),
    (ARRAY['paid','shipped','completed','refund_pending','refunded'])[1 + (g % 5)],
    NOW() - ((g % 365) || ' days')::interval
FROM generate_series(1, 100000) AS g
ON CONFLICT (order_no) DO NOTHING;

ANALYZE orders;

-- 2) 场景 A：按部门 + 时间倒序 Top-50（验证 idx_orders_dept_created 消除全表排序）
EXPLAIN (ANALYZE, BUFFERS)
SELECT order_no, customer_name, total_amount, status, created_at
FROM orders
WHERE department_code = 'ops_dept'
ORDER BY created_at DESC
LIMIT 50;

-- 3) 场景 B：退款悲观锁（验证仅走唯一索引 LockRows 锁单行，不升级表锁）
BEGIN;
SET LOCAL lock_timeout = '3000ms';
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, order_no, department_code, total_amount, status, previous_status
FROM orders
WHERE order_no = 'ORD-20261205-003'
FOR UPDATE;
ROLLBACK;

-- 4) 场景 C：审批台按部门 + 状态 + 时间倒序（验证最左前缀覆盖过滤 + 排序）
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, target_ref, amount, status, created_at
FROM approval_tasks
WHERE department_code = 'ops_dept' AND status = 'pending'
ORDER BY created_at DESC
LIMIT 50;
```

---

## 3. 执行计划优化要点与防退化红线

1. **避免索引失效（防全表 `Seq Scan`）**：
   - Text2SQL 生成日期过滤时，要求生成范围查询（`created_at >= NOW() - INTERVAL '14 days'`），禁止 `DATE(created_at) = ...` 包裹索引列；
   - `department_code` 始终置于复合索引最左列，与 `sql_guard.py` 自动注入的 `department_code IN (...)` 精确对齐。
2. **`FOR UPDATE` 锁粒度与死锁预防**：
   - `orders.order_no` 建有物理 `UNIQUE` 索引，`SELECT ... WHERE order_no = :orderNo FOR UPDATE` 执行计划为 `LockRows -> Index Scan using orders_order_no_key`，只锁定目标 1 行；
   - 在审批通过流程（`RefundService.resolveApproval`）中，**严格固定加锁顺序：`approval_tasks`（按主键 `id`）→ `orders`（按 `order_no`）**，杜绝跨事务反向加锁死锁；
   - 每个事务首行执行 `SET LOCAL lock_timeout = '3000ms'`，且严禁在 `@Transactional` 内调用外部 Python/LLM HTTP 接口，将行锁持有时间收敛在 **< 5ms**。
3. **ParadeDB 真库 `EXPLAIN (ANALYZE, BUFFERS)` 实测记录（已实跑）**：
   - 环境：`paradedb/paradedb:latest`（`huida-pg :5433`），已灌入全套部门/订单/审批与 3 份 L1–L3 文档切片及 32 条 LangGraph Checkpoints：
   - **按部门 + 状态过滤（`idx_orders_dept_status`）**：命中 `Index Scan using idx_orders_dept_status on orders`，`Buffers: shared hit=3`，Planning Time `0.503 ms`，**Execution Time `0.129 ms`**；
   - **退款行级悲观锁（`SELECT ... WHERE order_no = 'ORD-20261205-003' FOR UPDATE`）**：命中 `LockRows -> Index Scan using orders_order_no_key on orders`，`Buffers: shared hit=3`，Planning Time `0.111 ms`，**Execution Time `0.110 ms`**，精确单行锁零升级表锁；
   - **并发防重退验证**：`RefundLockTests.concurrentSmallOrderRefundAllowsExactlyOneSuccess`（8 线程并发仅 1 次成功）与真实全链路 `ORD-20261205-003`（¥389 → `refund_pending` → 主管批准 → `refunded` + `AsyncPostgresSaver` 恢复）均已实测通过。
