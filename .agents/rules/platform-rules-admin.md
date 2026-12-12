# Platform Rules（admin-naive）

> admin 后台的「平台」维度规则。与 [web-platform-rules.md](./web-platform-rules.md) 配合。
> 单平台后台（只有一套后台）的项目：本文件仅保留第一节的防误导护栏即可，双平台章节可删。

## 本 flavor 不适用多端规则

本项目是**单端浏览器 SPA**（admin-naive），**无跨端**（不做 H5 / 小程序 / App）。shared 层的多端规则（条件编译 / nativeBridge / `wx.*` / `plus.*`）**不适用**，请勿套用。Web 平台红线以 [web-platform-rules.md](./web-platform-rules.md) 为准。

## 本项目的「平台」= 多后台维度（若适用）

admin 后台常见的「平台差异」不是多端，而是**一套代码多个后台模式**（编译期环境变量切换，示例：`VITE_PLATFORM_TYPE=admin|tenant` 运营后台 / 租户后台）。若你的项目是单一后台，删除本节及 `.agents/project/platform-differences.md` 对应内容。

差异事实记入 `.agents/project/platform-differences.md`（接入者按实际重写），核心模式：

- 一套代码、两个独立部署站点（不同 API 域名 / 登录入口）。
- 编译期环境变量切换（vite `loadEnv` + `define`），不是运行时动态切换。
- 运行时工具函数分叉（示例 `isTenantMode()`）：登录入口 / 权限接口 / 路由地图 / 守卫按模式分叉。
- 数据隔离靠业务 ID 贯穿 DTO（示例 `tenantId` 字段），**非请求头注入**——请求层不感知平台。

## 多后台维度红线

- 路由地图、权限码枚举、登录入口按平台**分目录 / 分枚举**组织（见 [vue-router](../skills/vue-router-skill.md) / [admin-permission](../skills/admin-permission-skill.md) §3），禁止在业务代码里写平台 if 分支判断平台。
- 改动任一平台的登录 / 权限 / 路由链路时，Platform Risks 必须写明**两个平台分别的影响**，并双平台分别构建验证（构建命令矩阵见 `.agents/project/release-standard.md`）。
- 新增页面时确认挂在正确平台的路由地图下；公共页面（两平台共用）须声明双方 meta。

## 多项目维度（若适用）

多项目 / 多品牌构建（示例 `VITE_PROJECT=saas|brandA`）**不属于平台维度**，统一走 [multi-project-config 增强](../../../enhancements/multi-project-config/)，不要在本文件扩展。
