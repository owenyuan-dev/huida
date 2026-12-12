---
name: security
description: 安全编码基线专项（写码前遵循）：认证授权/数据安全/供应链/密钥证书/App加固/支付安全，覆盖登录支付钱包优惠券权限等高风险链路。触发：安全审计/安全审查/密钥管理/防重放/越权/脱敏/提审合规安全项。
freedom: medium
---

# Security Skill（安全编码基线专项）

## 1. Skill 目标

为项目**写代码之前**提供一份安全基线，覆盖前端 / 小程序 / App / 鸿蒙 / H5 的常见风险面。与 `review-skill` / `code-review-skill` 互补（本 Skill 是**写前基线**，review 是**写后审查**）。

- 写码前：命中高风险链路（登录 / 支付 / 钱包 / 优惠券 / 权限 / 全局 request·store）时，先按本 Skill 的 checklist 设计。
- 写码后：由 `code-review-skill` 的 Security 维度 + `testing-skill.md` 自审兜底。
- 审计：定期对照 `scheduled-audit-skill.md` 的依赖安全巡检执行。

> 借鉴来源：OWASP ASVS 4.0 / MASVS 2.0 / 腾讯安全编码规范 / 小程序安全合规要求。落地到本项目技术栈（uni-app + Vue3 + TS + Alova + 腾讯云）。

## 2. 触发词

`安全审计` / `安全审查` / `安全基线` / `密钥管理` / `防重放` / `越权` / `脱敏` / `token 存储` / `提审合规安全项` / `审计报告`

## 3. 高风险链路强制 checklist（写码前）

命中以下任一链路，**必须**逐项核对并在产出 `Human Review Focus` 中显式说明：

| 链路 | 必查项 |
|------|--------|
| 登录 / 认证 | token 存储位置、有效期、刷新机制、登出清理、SSO / 三方登录回调校验 |
| 授权 / 权限 | 越权 IDOR 检查（仅校验"是否登录"不足，须校验"资源归属"）、前端鉴权不可替代后端 |
| 支付 / 订单 | 支付签名防重放、金额校验、订单幂等、回调验签、防越权查他人订单 |
| 钱包 / 优惠券 | 金额运算精度（用分/厘整数，禁浮点）、领取幂等、库存扣减原子性 |
| 全局 request / store | 请求加密、token 注入、错误统一处理不泄露内部信息、store 敏感数据脱敏 |

## 4. 分领域基线

### 4.1 认证与会话（token）

- **禁止**明文把 JWT / access token 存到易读位置；小程序用 `uni.setStorageSync` 前评估脱敏；App 端评估 keychain / 系统加密存储。
- token 过期必须触发刷新，刷新失败走登出，不能静默挂起（memory：`initWxSDK` 无超时致 onLaunch 挂起）。
- 登出必须清理本地 token + 内存态 store，不能残留。
- 敏感接口（支付 / 钱包）token 丢失时禁止降级为"游客可用"。

### 4.2 数据安全与隐私

- PII（手机号 / 身份证 / 地址）最小化：只在必要场景收集，展示脱敏（如 `138****1234`）。
- 日志 / 埋点禁止输出明文 token、完整手机号、支付单号。
- 非必要数据不进 storage；必要数据按生命周期清理。
- WebView 注入防护：禁止拼接不可信 HTML / 脚本执行；外部跳转 / 回调 URL 校验 scheme。

### 4.3 供应链依赖

- 新依赖引入前：确认维护活跃度、许可证、大小（对齐 `performance-skill.md`「不为小优化引入大依赖」）。
- 依赖安全：定期 `pnpm audit --audit-level=high`（对齐 `scheduled-audit-skill.md` §4）。
- 版本锁定：用 lockfile，禁止无理由版本漂移；升级走迁移评估（`migration` 类 skill / refactor workflow）。

### 4.4 密钥 / 证书 / 配置

- AppID / 微信 / 支付宝密钥 / iOS 描述文件 / Android keystore / 支付密钥：**禁止入库**，走环境变量 / 构建期注入（`config/projects` 与 `env/`）。
- `manifest.config.ts` 的 signingConfigs 由 HBuilderX 维护本机绝对路径 + 加密密码，**不提交明文**。
- 前端能拿到的密钥（如地图 AK）只用于非敏感场景；服务端密钥必须在后端，禁止下发前端。

### 4.5 App / 平台安全

- 反编译 / 抓包：评估混淆 / 加固（正式包）；调试模式关闭。
- SSL pinning：支付 / 登录等高敏链路评估是否启用（需团队决策，涉及证书轮换成本）。
- 鸿蒙 / 小程序：遵守平台安全规范（`app-review-skill` 合规项、小程序隐私接口授权）。

## 5. 产出要求

命中高风险链路时，产出除常规五项外，`Human Review Focus` 必须含**安全自检结论**：

```md
## Security Checklist
- [ ] token 存储 / 刷新 / 登出
- [ ] 越权 / 资源归属校验
- [ ] 支付 / 金额 / 幂等 / 回调验签
- [ ] PII 脱敏 / 日志脱敏
- [ ] 依赖安全（audit 无 high）
- [ ] 密钥未入库 / 未下发前端
```

## 6. 与相关 Skill 边界

| Skill | 分工 |
|-------|------|
| `review-skill` / `code-review-skill` | 写后审查（Security 维度），发现并标记问题 |
| `testing-skill.md` | 安全相关用例（越权 / 幂等 / 脱敏）验证 |
| `scheduled-audit-skill.md` | 周期依赖安全巡检（`pnpm audit`） |
| `app-review-skill` | 提审合规（资质 / 隐私 / 平台规范） |
| `privacy-doc-skill` | 隐私政策 / 用户协议文档生成 |
| `high-risk-rules.md` | 高风险链路标记（本 Skill 的 checklist 落点） |
