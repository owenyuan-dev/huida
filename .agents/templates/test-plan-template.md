# `.agents/templates/test-plan-template.md`

> 测试计划模板。本项目当前**未配置独立测试框架**（无 Vitest/Jest/Playwright），此模板用于规划手工测试与未来接入自动化时的范围。
> 配套 `.agents/skills/core/testing-skill.md`、`.agents/workflows/development.md`、`.agents/workflows/bugfix.md`。

---

## 测试范围

| 维度 | 内容 |
|------|------|
| 任务 | <需求/Bug 标题> |
| 关联 PR | <链接> |
| 涉及模块 | <src/...> |
| 涉及平台 | <H5 / mp-weixin / App / 鸿蒙 / 支付宝 / 抖音> |
| 涉及链路 | <登录 / 支付 / 订单 / 直播 / IM / ...> |
| 是否 High Risk | <是 / 否> |

## 自动化测试（当前覆盖情况）

> 项目暂无自动化测试框架。如本次新增自动化用例，注明类型与运行方式。

### Unit（单元测试）

- 框架：<暂无 / Vitest（待引入）>
- 覆盖范围：<utils / store / hooks / ...>
- 运行命令：<`pnpm test` 或说明未配置>

### Composable（组合式函数测试）

<!-- 本项目 hook 密集（分页、倒计时、上传状态、表单提交、优惠券领取、邀请码流程等），Composable 层是测试重点。 -->

- 覆盖范围：<useXxx / usePaging / useInviteCodeFlow / CouponRedemption / ...>
- 关键状态机：<loading / empty / error / success / 取消 / 重复点击>
- 运行方式：<暂无 / Vitest + @vue/test-utils（待引入）>

### Component（组件测试）

- 覆盖范围：<具体组件>
- 运行方式：<>

## 手工 / E2E 测试

### H5 E2E

- [ ] 核心路径：<登录 → 首页 → 商品 → 下单 → 支付>
- [ ] 响应式布局 / 主流浏览器
- [ ] 埋点上报

### 小程序真机（mp-weixin / 支付宝 / 抖音）

- [ ] 真机型号：<>
- [ ] 基础库版本：<>
- [ ] 授权 / 登录 / 支付流程
- [ ] 分享 / 剪贴板口令
- [ ] 弱网 / 无网兜底

### App 真机（Android / iOS）

- [ ] Android 机型 / 系统版本：<>
- [ ] iOS 机型 / 系统版本：<>
- [ ] 原生权限（定位/相册/相机/推送/支付）
- [ ] 微信 SDK（APP 端 tt-wechat-pro）
- [ ] 热启动 / 冷启动 / 后台恢复

### 鸿蒙专项（app-harmony）

- [ ] 平台分支标识 `APP-HARMONY` 生效
- [ ] 无 `plus.*` / `document.*` / `window.*` 误用
- [ ] `<image>` 非 SVG
- [ ] 第三方插件 `harmony` 字段兼容

## 回归路径

<!-- 本次改动可能影响的关联路径，需回归验证。 -->

- [ ] <关联路径 1>
- [ ] <关联路径 2>

## 验收标准

<!-- Definition of Done。 -->

- [ ] 所有勾选项通过
- [ ] High Risk 链路（若有）人工复核完成
- [ ] 无 P0/P1 遗留缺陷
- [ ] 验证人：<>

## Commands

<!-- 本次测试实际执行的命令。提交前至少运行 lint + type-check；新增自动化测试时补 test 相关命令。 -->

- [ ] `pnpm lint`
- [ ] `pnpm type-check`
- [ ] <`pnpm test` / `pnpm test:run` / `pnpm test:coverage`（若已引入 Vitest）>
- [ ] <其他构建/平台验证命令>

## Residual Risk

<!-- 残留风险：本次测试未能覆盖、或需后续跟进验证的平台/链路/场景。无则写「无」。 -->

- <残留风险 1：如某端真机未验证、某边界场景未覆盖、依赖第三方未联调>
- <残留风险 2>

## 不做事项

- 不跳过平台验证就标记通过。
- 不以「没发现问题」为由省略测试缺口说明。
- 不在高风险链路（支付/订单/钱包）省略真机验证。
