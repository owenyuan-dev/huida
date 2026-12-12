# Platform Differences

> 来源：`docs/guide/04-multi-platform-adapter.md`、`docs/guide/11-multi-platform-diff-matrix.md`
> 最后校准：2026-06-30

## 平台分支标识

| 平台 | 标识 | 注意 |
| --- | --- | --- |
| H5 | `H5` | 浏览器能力、微信 JS-SDK、URL 跳转差异 |
| 微信小程序 | `MP-WEIXIN` | 登录、支付、分享、小程序跳转需开发者工具和真机验证；**禁 `<component :is>`**（Schema 渲染用静态 v-if，mp 编译器无法静态分析动态组件） |
| Android/iOS | `APP-PLUS` | 不包含鸿蒙 |
| 鸿蒙 App | `APP-HARMONY` | 不假设 `plus.*` 可用 |
| 全部 App | `APP` | 包含 Android/iOS/鸿蒙 |
| 支付宝小程序 | `MP-ALIPAY` | 覆盖薄弱，发布前专项回归 |
| 抖音小程序 | `MP-TOUTIAO` | 覆盖薄弱，发布前专项回归 |

> 接入者：按目标项目实际启用的平台裁剪本表（示例为 uni-app 全端清单；仅 H5/微信的项目删去未启用行）。条件编译只支持 `\|\|` 不支持 `&&`；iOS/Android 不用条件编译区分（用 `uni.getSystemInfoSync().platform`）。

## 平台能力收敛

平台能力不要散落在页面、hooks、组件、store、API 中。推荐链路：

```text
page
→ hooks
→ services
→ nativeBridge / adapter
```

优先收敛到：

- `src/utils/nativeBridge/`
- `src/services/`
- `src/utils/permissionInterceptor.ts`
- 已有平台 adapter

## 验证重点

| 能力 | 必验平台 |
| --- | --- |
| 登录/登出 | H5、微信、App、支付宝、抖音、鸿蒙 |
| 支付 | H5、微信、App、支付宝、抖音；鸿蒙视能力验证 |
| 分享 | 微信、App、H5 兜底、支付宝/抖音专项 |
| 扫码 | 微信、支付宝、抖音、App、鸿蒙 |
| 上传/相册 | H5、微信、App、支付宝 |
| 包体 | 微信、App、支付宝 |

## 规则引用

- 平台 API、平台分支、条件编译、图片格式等红线见 `.agents/rules/platform-rules.md`。
- 支付、分享、扫码、上传、定位、推送等高风险能力见 `.agents/rules/high-risk-rules.md`。

本文件只记录平台差异事实和验证矩阵；禁止事项以 rules 为准，避免重复维护。
