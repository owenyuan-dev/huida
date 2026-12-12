---
applicable_flavors: [<FRAMEWORK>, admin-naive]
---

# Performance Skill

## 1. Skill 目标

本 Skill 用于约束 AI 在 <FRAMEWORK> 多端项目中识别和优化性能风险，重点覆盖首屏、包体、长列表、图片、请求、渲染和平台差异。

## 2. 适用场景

- 新页面开发。
- 长列表页面。
- 图片密集页面。
- 直播、短视频、IM、商城页面。
- 小程序包体优化。
- 页面卡顿或白屏排查。
- PR Review 性能风险。

### 不适用

- 功能正确性与缺陷评审 → `review-skill.md`
- 像素级样式还原验收 → `ui-verification-skill.md`
- 发布与包体回归流程 → `release-skill.md`

## 3. 性能检查维度

### 首屏

- 首屏请求数量。
- 是否串行请求过多。
- 是否有可延迟加载内容。
- 是否有骨架屏或 loading。
- 是否重复初始化 IM、SDK、埋点。

### 包体

- 是否新增大依赖。
- 是否把模块页面放入主包。
- 是否跨模块引用导致包体膨胀。
- 图片和静态资源是否过大。
- 小程序分包是否合理。
- **主包瘦身**（主包超 2M 专项）：P0 已完成（app-icons 平台隔离 ~165K / vue-i18n 卸载 / aegis 异步加载）；P1 待实施（IM/<THIRD_PARTY_IM_SDK> 136 文件下沉 <BUSINESS_DOMAINS> 模块）。新增主包资源前评估体积，详见 `.agents/plans/active/shared/mp-main-package-slimming/`。

### 列表

- 是否分页。
- 是否防重复请求。
- 是否使用 `z-paging` 或 `useZPaging`。
- 列表项是否过重。
- 是否有曝光埋点批量上报。

### 图片

- 是否使用合适尺寸。
- 是否懒加载。
- `<image>` 是否误用 SVG。
- 是否有占位和失败态。

### 响应式

- 是否把大对象全部 reactive。
- 是否有不必要 deep watch。
- computed 是否过重。
- watch 中是否重复请求。

## 4. <FRAMEWORK> 多端注意

- 小程序关注包体、setData 频率、原生组件层级。
- App 关注真机性能、原生插件、SQLite、视频和直播 SDK。
- H5 关注首屏资源、路由回跳、浏览器 API 隔离。
- 鸿蒙关注平台分支和插件兼容。

## 5. 输出格式

```md
## Performance Scope

## Current Risk

## Optimization Plan

## Package Impact

## Runtime Impact

## Platform Risks

## Validation

## Tradeoffs
```

## 6. Review Checklist

```text
[ ] 是否影响主包 / 模块体积
[ ] 是否新增大依赖
[ ] 是否长列表分页
[ ] 是否防重复请求
[ ] 是否图片过大或 SVG
[ ] 是否有不必要 deep watch
[ ] 是否有未清理定时器
[ ] 是否首屏串行请求过多
[ ] 是否需要真机性能验证
```

## 7. 禁止事项

- 禁止为小优化引入大依赖。
- 禁止无基准地声称性能提升。
- 禁止牺牲业务正确性换性能。
- 禁止忽略小程序和 App 的差异。

