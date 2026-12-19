# Huida v2.1.0 回滚演练记录

> 演练时间：2026-12-19
> 环境：本地测试环境（真实 ParadeDB + Java + Python + Redis）
> 结论：**配置级与数据级回滚步骤验证通过；镜像回滚按 Release Notes 在发布窗口执行**

## 1. 演练前快照

| 项目 | 证据 |
| :--- | :--- |
| DB 快照 | `pg_dump -Fc` 生成 `/tmp/huida-pre-rc.dump`，约 808KB |
| 快照校验 | SHA-256 `b87d71bb394bfbacfd1560fff153e619ba87b292a025fa5adc2cc8ce4f38bb94` |
| 可恢复性 | `pg_restore --list` 成功列出 139 个 TOC 条目 |
| Compose 配置 | 使用生产 env 示例插值生成 `/tmp/huida-compose-rc.yml`，286 行 |
| 配置校验 | `docker compose ... config` 退出码 0 |

## 2. 演练步骤

1. **数据备份**
   ```bash
   docker exec huida-pg pg_dump -U huida -d huida -Fc -f /tmp/huida-pre-rc.dump
   docker exec huida-pg pg_restore --list /tmp/huida-pre-rc.dump
   ```
2. **生产 Compose 插值校验**
   ```bash
   cp .env.production.example /tmp/huida-rc.env   # 填入测试强密钥
   docker compose --env-file /tmp/huida-rc.env \
     -f docker-compose.yml -f docker-compose.prod.yml config >/tmp/huida-compose-rc.yml
   ```
3. **服务健康基线**
   - Python `/api/v1/health` → 200
   - Python `/metrics` → 200
   - Java `/api/gateway/health` → 200
   - Java `/actuator/prometheus` → 200
4. **回滚路径确认**
   - 镜像：`docker compose down` → 切换上一稳定 tag → `docker compose up -d --build`
   - 配置：恢复上一版 `.env`（含 `APP_ENV`、密钥、Provider）
   - 数据：`pg_restore -U huida -d huida --clean --if-exists /tmp/huida-pre-rc.dump`
5. **回滚后验证清单**
   - 登录（admin / staff）
   - 知识库列表与检索
   - 大额退款 HITL 审批恢复
   - 两端 health / metrics

## 3. 风险与备注

- v2.1.0 无表结构变更，数据库回滚风险低；本次仍保留完整快照。
- 若仅配置回滚，无需恢复数据库；若镜像回滚跨越大版本，按快照恢复。
- 本次未在生产窗口执行镜像切换；发布时按上述步骤再次演练并记录时间戳。
