# 02 · 路由与布局体系

> admin-naive 工程指南。搭好后把实际结构回填 [vue-router-skill](../skills/vue-router-skill.md) / [admin-layout-skill](../skills/admin-layout-skill.md) §3。

## 1. 路由模式（选定后锁定）

| 模式 | 优点 | 代价 |
|------|------|------|
| `createWebHashHistory` | 免 nginx `try_files`，部署零配置 | URL 带 `#` |
| `createWebHistory` | URL 干净 | 需服务端 `try_files $uri /index.html` 兜底 |

**选定后禁止切换**：部署配置、登录回跳、URL 工具都按所选模式假设。

## 2. 模块化路由组织

```
src/router/
├── index.ts        # createRouter + setupRouter
├── guard/          # 守卫数组（beforeEachGuardsList）
└── maps/           # 路由地图（单套 or 按平台分目录 maps/<platform>/）
    └── <module>.map.ts
```

- 路由 name 统一枚举（示例 `src/enums/routes.ts` 的 `RoutesName`），跳转用 `{ name }`，禁硬编码路径。
- 新页面 = 地图补路由项 + 枚举补 name，两处同步。

## 3. 布局挂载模式

模块容器路由的 `component` 挂布局，业务页作为子路由：

```ts
[RoutesName.MallModule]: {
  path: '/mall',
  component: BlankLayout,
  meta: { title: '商品', icon: CubeOutline },
},
```

布局选型（Main / MultipleTabs / Blank / Form / Detail / Drawer / Tabs / Tree）见 [admin-layout-skill](../skills/admin-layout-skill.md) §4。

## 4. 菜单与路由同源

菜单由路由地图 `meta.title/icon` 经权限过滤生成，**不另建菜单配置数组**。改菜单 = 改路由 meta。

## 5. 守卫数组化

守卫逻辑（进度条 / 未匹配兜底 / 鉴权 / 平台守卫）以独立函数追加进 `beforeEachGuardsList`，统一注册；禁止散落 `router.beforeEach`。

## 6. 验收清单

- [ ] 新增页面后：菜单出现、面包屑正确、刷新不 404。
- [ ] 未登录访问受保护页 → 跳登录页并带 redirect。
- [ ] 守卫顺序符合预期（进度条最先，鉴权兜底）。
