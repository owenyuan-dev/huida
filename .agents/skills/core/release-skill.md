---
applicable_flavors: [<FRAMEWORK>, admin-naive]
---

# Release Skill

## 1. Skill 目标

本 Skill 用于规范 AI 辅助发布检查、发布说明、Changelog、回滚方案和发布后验证。AI 不能替代发布负责人做最终发布决策。

## 2. 适用场景

- H5 发布。
- 微信小程序发布。
- App Android / iOS 发布。
- 鸿蒙发布。
- 多项目构建。
- 热修复、灰度、回滚。
- 发布前 PR Review。

### 不适用

- 日常 diff Review → `review-skill.md`
- 环境联调与启动失败排查 → `env-debug-skill.md`
- 多项目配置变更 → `saas-config-skill.md`

## 3. 本项目发布关注点

配置来源：

```text
config/projects/*.ts
env/.env.*
env/.env.project
<路由配置源>
<应用配置源>
```

生成产物：

```text
src/<路由配置>
src/<应用配置>
src/Info.plist
src/androidPrivacy.json
```

规则：

1. 不直接手改生成文件。
2. 生产发布优先使用 CLI 构建。
3. 多项目配置必须确认项目名、环境、平台。
4. App 构建前确认预处理脚本产物。
5. 小程序发布前确认合法域名、AppID、包体和审核风险。

## 4. 发布检查

### 通用

- 分支和 commit 范围。
- 版本号。
- 环境变量。
- API baseURL。
- 静态资源路径。
- 埋点环境。
- 已知问题。
- 回滚方案。

### H5

- 静态资源路径。
- 登录回跳。
- 支付回跳。
- 浏览器兼容。

### 微信小程序

- AppID。
- 合法域名。
- 模块体积。
- 权限说明。
- 审核风险。
- 真机预览。

### App

- 包名 / Bundle ID。
- versionCode / versionName。
- 权限和隐私协议。
- 支付、分享、上传、推送。
- Android / iOS 真机验证。

### 鸿蒙

- `APP-HARMONY` 平台分支。
- 插件兼容。
- 权限配置。
- 真机或模拟器验证。

## 5. 输出格式

```md
## Release Scope

## Build Command

## Config Checks

## Platform Checks

## Changelog

## Release Note

## Rollback Plan

## Post-release Verification

## Human Approval Required
```

## 6. 高风险规则

以下发布必须人工确认：

- 支付、订单、钱包、优惠券。
- 登录、权限、隐私协议。
- App 权限变化。
- 小程序 AppID / 域名变化。
- 生产环境配置变化。
- 构建脚本变化。

## 7. 禁止事项

- 禁止 AI 单独决定发布。
- 禁止未确认环境就生成上线结论。
- 禁止无回滚方案发布高风险功能。
- 禁止自动修改生产配置并发布。
- 禁止忽略发布后验证。

