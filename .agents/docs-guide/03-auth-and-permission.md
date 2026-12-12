# 03 · 登录认证与三层权限

> admin-naive 工程指南。搭好后把实际模型回填 [admin-permission-skill](../skills/admin-permission-skill.md) §3。

## 1. 登录与 Token

- 登录成功 → token + 权限码写入 userStore（持久化 `<STORE_LAYER>`，刷新不丢）。
- `<HTTP_LAYER>` 拦截器统一注入 `Authorization: Bearer <token>`；业务代码不碰 token。
- 401 / 指定失效码（示例 `1001/1002/11003/401`）→ 清 store → 跳登录页（带 redirect）。
- 多后台项目：登录入口 / 权限接口按平台分叉（示例 `isTenantMode()`）。

## 2. 权限码集中声明（★ 核心）

```ts
// src/enums/authKeys.ts（示例：多平台用多套枚举分治）
export const RoutesAuth = {
  MallModule: 'mall.module',
  ProductManagement: 'mall.product',
} as const;

export const AdminRoutesAuth = { ... } as const;   // 运营端独立一套
```

- 权限码**只在枚举声明一次**，路由 meta、按钮、事件校验全部引用常量；禁止散落字符串字面量。

## 3. 三层权限落地

| 层级 | 实现 | 关键点 |
|------|------|--------|
| 路由级 | 守卫读 `to.meta.auth` + `hasAuth()` | 白名单集中声明；无权限跳 403 |
| 菜单级 | 路由地图经权限过滤（与路由同源） | 菜单与可访问路由同一份过滤结果 |
| 按钮级 | `v-auth` 指令 / `hasAuth()` / `checkAuthAndWarn()` | 修饰符 `.disabled` 置灰、`.hidden` 隐藏、默认移除 |

## 4. 动态路由（后端菜单模式，若选）

登录后拉菜单树 → `transformMenusToRoutes` → `router.addRoute('layout', r)`；刷新时从持久化恢复并重新注入，加载完成前全局 loading 拦截。

## 5. 验收清单

- [ ] 无权限用户：直接输 URL 进不去（跳 403），菜单不可见，按钮按修饰符处理。
- [ ] 刷新页面：权限与动态路由不丢。
- [ ] token 失效：自动登出跳登录，登录后回到原页。
- [ ] 多后台项目：两套权限码枚举各自生效，未混用。
