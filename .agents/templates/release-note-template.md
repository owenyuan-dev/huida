# `.agents/templates/release-note-template.md`

> 发布说明模板。配套 `.agents/workflows/release.md`、`.agents/project/release-standard.md`。
> 不要硬编码真实密钥、AppID、生产地址。

---

## 版本信息

| 维度 | 值 |
|------|------|
| 版本号 | <x.y.z> |
| 项目 | <saas / qianyueji>（见 `config/projects/`） |
| 发布平台 | <H5 / mp-weixin / App Android / App iOS / 鸿蒙 / 支付宝 / 抖音> |
| 发布环境 | <test / production> |
| 发布时间 | <YYYY-MM-DD> |
| 发布人 | <负责人> |

## 发布内容

<!-- 本次发布的改动要点，按类型分组。 -->

### Features（新功能）

- <>

### Bug Fixes（修复）

- <>

### Improvements（优化）

- <>

### Breaking Changes（破坏性变更）

- <>

## 配置检查

<!-- 发布前必须确认的配置项。 -->

- [ ] `config/projects/<project>/`（`index.ts` + `app.ts`）已更新并核对
- [ ] `env/.env.*` 配置正确（自动生成的 `.env.project` 已重新生成）
- [ ] `<应用配置源>`（AppID、版本、权限）已核对
- [ ] `<路由配置源>` 路由配置已核对
- [ ] 主题色 / 多项目配置已验证
- [ ] App 权限（Android/iOS/鸿蒙）已确认

## 已知问题

<!-- 本次发布已知但未解决的问题，及规避方式。 -->

- <已知问题 + 规避方式>

## 回滚方案

<!-- 出现严重问题时如何回滚。 -->

- 回滚方式：<回退 commit / 版本号 / 配置开关 / 小程序回退版本>
- 回滚验证：<回滚后需验证的点>

## 发布后验证

<!-- 发布后必须验证的路径与平台。 -->

- [ ] 核心链路冒烟：<登录 / 支付 / 订单 / 直播 / IM>
- [ ] 多端启动正常：<H5 / mp-weixin / App>
- [ ] 无新增长尾崩溃
- [ ] 埋点 / 日志上报正常
- [ ] 验证人：<>
