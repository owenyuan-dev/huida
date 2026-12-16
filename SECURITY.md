# Security Policy

## 报告漏洞

请**不要**通过公开 Issue 报告安全问题。请通过 GitHub Security Advisories（仓库 Security 标签页）或邮件联系维护者，并附上复现步骤、影响范围与建议修复。

## 部署安全基线

- 生产环境必须设置 `APP_ENV=production`。
- 必须设置并替换 `ADMIN_API_KEY`、`INTERNAL_API_TOKEN`、`GATEWAY_JWT_SECRET`。
- 公网/局域网部署请配置 `WIDGET_API_KEY`，并在反向代理层启用 HTTPS 与限流。
- 演示账号密码仅用于本地演示，禁止在生产环境保留默认口令。
- 直连 `/rag-api` 的请求默认按 `public` 部门与最高密级 1 处理；部门级检索请经 Java 网关 `/gateway-api` 携带 JWT，由网关派生 `X-Allowed-Departments` / `X-Max-Security-Level`。
