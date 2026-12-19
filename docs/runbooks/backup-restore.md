# 备份与恢复手册

## 1. 备份

```bash
ENV_FILE=.env.production ./scripts/backup_pg.sh
# 产物：backups/huida-YYYY-mm-dd_HHMMSS.sql.gz（默认保留 14 天）
```

- 建议每日 02:00 UTC 定时执行，并同步到异地对象存储。
- 备份前确认 `pg_isready` 与磁盘余量 ≥ 数据库大小 2 倍。

## 2. 校验

```bash
gzip -t backups/huida-*.sql.gz
gunzip -c backups/huida-YYYY-mm-dd_HHMMSS.sql.gz | head -5
```

## 3. 恢复演练（推荐先恢复到临时库）

```bash
docker compose exec -T paradedb createdb -U huida huida_restore_test
gunzip -c backups/huida-YYYY-mm-dd_HHMMSS.sql.gz | \
  docker compose exec -T paradedb psql -U huida -d huida_restore_test
# 验证表数量与关键行数后删除临时库
```

## 4. 生产恢复

1. 停止写入：`docker compose stop gateway api`
2. 恢复主库：
   ```bash
   gunzip -c backups/huida-YYYY-mm-dd_HHMMSS.sql.gz | \
     docker compose exec -T paradedb psql -U huida -d huida
   ```
3. 启动：`docker compose start gateway api`
4. 验证：登录、知识库检索、审批列表、`/api/v1/health`、`/api/gateway/health`。

> RPO 取决于备份频率（建议 ≤ 24h）；RTO 目标 ≤ 30 分钟（单库恢复 + 健康检查）。
