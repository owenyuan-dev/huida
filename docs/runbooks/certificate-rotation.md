# 证书轮换手册

## 1. 自动 ACME（推荐）

Caddy 默认自动申请/续期 HTTPS 证书，证书保存在 `caddy_data` volume：

```bash
docker compose --env-file .env.production -f docker-compose.yml -f docker-compose.prod.yml \
  exec caddy caddy list-certificates
```

- 续期无需人工操作；确认 80/443 出网可达 Let's Encrypt。
- 轮换域名：更新 `KB_DOMAIN` 后 `docker compose up -d caddy`，观察日志 `certificate obtained`。

## 2. 企业内网 CA / 手动证书

1. 将 `fullchain.pem` / `privkey.pem` 挂载到 Caddy 容器。
2. 在 Caddyfile 中配置 `tls /certs/fullchain.pem /certs/privkey.pem`。
3. 校验并平滑重载：
   ```bash
   docker compose exec caddy caddy validate --config /etc/caddy/Caddyfile
   docker compose exec caddy caddy reload --config /etc/caddy/Caddyfile
   ```
4. 用 `openssl s_client -connect kb.example.com:443 -servername kb.example.com` 检查有效期与链。

## 3. 回滚

- 保留上一份证书与 Caddyfile 备份；重载失败时恢复文件并再次 `caddy reload`。
- 不要在证书过期当天才轮换；建议提前 30 天。
