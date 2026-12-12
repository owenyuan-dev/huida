# High Risk Rules

> 来源：`AGENTS.md`、`.agents/hooks/validation-checklist.md`
> 最后校准：2026-06-30

## 高风险业务链路

以下变更必须标记 High Risk，并进入人工 Review：

- 登录、注册、认证、权限。
- 支付、订单、退款、钱包、优惠券。
- 上传、定位、消息推送。
- 直播间、课程房间、交易链路、营销管理。
- 直播埋点（`src/services/track/`：watchReportService 回调 + 直播广场曝光批量上报）。
- schema 覆盖页 codegen 产物（`src/pages/*/index.<project>.vue` 禁手改，`pnpm gen:schema-page` 重建）。
- 颜色 token 体系（`src/style/_theme.scss` 封闭色板，禁硬编码 `#fff`/`#333`/`#666`/`#999`/`#f8f8f8`）。
- 邀请 / 口令系统（`useInviteCodeFlow` + `shareService` + scheme URL / 剪贴板兜底）。
- 全局 request、token、storage、store。
- 路由拦截、公共组件、平台 adapter/nativeBridge。
- `<路由配置源>`、`<应用配置源>`、`config/projects/*`、环境变量、构建和发布脚本。
- AppID、支付配置、合法域名、App 权限、包名、版本号、SDK 配置。

## 高风险输出要求

涉及高风险链路时，AI 输出必须包含：

```md
## Impact Scope
## Platform Risks
## Tests / Validation
## Human Review Focus
```

并明确：

- 哪些端必须验证。
- 哪些链路必须人工复核。
- 是否需要 SDD proposal / tasks / spec delta。
- 是否涉及生成文件源头。
- 是否涉及生产环境、真实支付、真实用户数据或发布配置。

## 禁止事项

- 不让 AI 单独决定发布。
- 不自动修改生产配置并上线。
- 不通过 MCP 或脚本执行数据库写操作、发布操作、真实支付操作。
- 不绕过 lint、type-check、CI 或人工 Review。
- 不把生产密钥、AppID、token、cookie 写入仓库。
- 不把高风险业务策略仅交给 AI 判断，必须保留业务负责人或对应端负责人复核。
