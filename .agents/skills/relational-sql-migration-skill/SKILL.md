---
name: relational-sql-migration-skill
description: Use when designing PostgreSQL or MySQL schemas, writing Drizzle/Prisma/Alembic/Flyway migrations, optimizing slow SQL queries and composite indexes, implementing money/inventory concurrency locks, or configuring pgvector indexes.
metadata:
  applicable_flavors: "database,backend-node,backend-python,backend-java,fullstack"
---

# 关系型数据库（PostgreSQL / MySQL / pgvector）生产工程规范

## 1. 表结构建模铁律

1. **命名与基础字段**：表名与字段名统一 `snake_case`；每张业务表必须具备主键、创建时间 `created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()`、更新时间 `updated_at`；多租户表强制包含 `tenant_id` 并将其置于联合索引首列。
2. **数据类型红线**：
   - **金额/费率**：强制使用 `NUMERIC(12, 2)` / `DECIMAL` 或以“分”为单位的 `BIGINT`，**绝对禁止 `FLOAT / REAL / DOUBLE`**。
   - **长文本与动态结构**：AI 生成内容、Markdown、长原因一律用 `TEXT`（严禁拍脑袋设 `VARCHAR(255)` 导致线上截断报错）；半结构化扩展元数据用 PostgreSQL `JSONB`（避免无休止加稀疏列）。
   - **时间**：PostgreSQL 统一使用带时区的 `TIMESTAMPTZ`（落库 UTC）。

## 2. 零停机平滑迁移（Expand-Contract 铁律）

- **生产环境严禁手敲 DDL 改表或用 `drizzle-kit push` / `prisma db push` 直推生产**：一切表结构变更必须通过版本化迁移工具（Drizzle Migrate `drizzle-kit generate` / Prisma Migrate / Alembic / Flyway）生成 SQL 并纳入 Git 评审。
- **不停机删改列三步走（Expand → Migrate → Contract）**：
  1. **Expand**：先新增可空列或带默认值新列（PostgreSQL 大表加外键/索引须评估锁表影响，大表建索引使用 `CREATE INDEX CONCURRENTLY`）；
  2. **Migrate**：发布兼容新旧列的代码并回填历史数据；
  3. **Contract**：确认无旧实例读取后，在下一版本迁移中删除废弃旧列。**严禁在发版同一时刻直接 `RENAME / DROP COLUMN` 导致滚动发布期间旧 Pod 全面报错！**

## 3. 索引设计与慢查询调优

- **外键与高频过滤列必建索引**：关联外键列（`user_id`、`space_id`、`order_no`）与高频 `WHERE + ORDER BY` 组合必须建联合索引，严格遵循**最左前缀原则**（如 `(tenant_id, status, created_at DESC)`）。
- **防索引失效**：禁止在索引列上套函数计算（`WHERE DATE(created_at) = ...` 应改为范围查询 `created_at >= ... AND created_at < ...`）、禁止隐式类型转换（字符串列传数字）、禁止无全文索引支撑的前置模糊匹配 `LIKE '%keyword'`。
- **复杂 SQL 必验执行计划**：上线多表 JOIN / 报表聚合前执行 `EXPLAIN (ANALYZE, BUFFERS)`，确认核心大表走 `Index Scan / Bitmap Index Scan` 而非全表 `Seq Scan`。
- **pgvector 向量检索规范**：生产环境优先建 **HNSW** 索引（`USING hnsw (embedding vector_cosine_ops)`）；带租户/知识库权限过滤时，必须先确保元数据过滤与向量召回不发生“后置过滤空召回（Post-filter starvation）”问题。

## 4. 并发一致性与幂等防重（支付 / 退款 / 扣库存必考）

- **严禁“先 SELECT 判断状态，再在应用内存算完 UPDATE”无锁裸奔**（并发双击下 100% 发生重复退款或超卖！）。
- **三种标准防并发写脏手段（至少落地其一 + 唯一键兜底）**：
  1. **条件原子更新（CAS / 乐观锁）**：`UPDATE orders SET status = 'refunded', version = version + 1 WHERE id = $1 AND status = 'paid' AND version = $2`，检查受影响行数 `rowCount === 1`；
  2. **悲观行锁**：事务内 `SELECT status FROM orders WHERE id = $1 FOR UPDATE` 锁住目标行后再校验与变更；
  3. **物理唯一幂等表（终极兜底）**：外部 Webhook / 退款单必须建唯一约束（如 `UNIQUE(provider_event_id)` 或 `UNIQUE(order_id, idempotency_key)`），靠数据库物理约束保证绝不重复入账。
