---
applicable_flavors: [admin-naive]
---
# Vue Router Skill

> admin-naive flavor 的 vue-router 路由规范。§3 项目占位由接入者按实际回填。

## §1 目标

统一路由组织、懒加载、meta 字段、守卫鉴权，避免硬编码路径与鉴权遗漏。

## §2 适用场景

- admin-naive flavor 的 `src/router/` 与所有页面跳转（多平台/多租户后台共用一套路由骨架）。

## §3 项目占位（接入者填）

- [ ] **路由模式（选定后锁定）**：`createWebHashHistory`（免 nginx 配置，URL 带 `#`）还是 `createWebHistory`（需 `try_files` 兜底）。**选定后禁止切换**——部署与登录回跳按所选模式假设实现（示例：hash 模式下 `getHashPath` 类工具依赖 hash），改动须全量回归。
- [ ] **路由组织结构**：单套 `routes/` 目录，还是按维度分地图（示例：`maps/{admin,tenant}/<module>.map.ts`，编译期按环境变量聚合）。多平台/多租户后台选后者。
- [ ] **路由 name 枚举**：统一枚举位置（示例：`src/enums/routes.ts` 的 `RoutesName`）。
- [ ] **登录页路径**：单平台 `/login`；双平台各自登录页（示例：`/login` 与 `/tenant/login`）。
- [ ] meta 字段定义：`title` / `auth`(权限码) / `icon` / `keepAlive` / `hidden`（你的实际字段集，`auth` 对接 [admin-permission](./admin-permission-skill.md)）。
- [ ] 守卫数组位置（示例：`src/router/guard/beforeEachGuards.ts` 的 `beforeEachGuardsList`）。
- [ ] 403 / 404 / 500 兜底路由 name。
- [ ] 是否用文件路由（`unplugin-vue-router` 自动生成 routes）。

## §4 基础规则

### 模块化组织（示例结构）

```
src/router/
├── index.ts            # createRouter（选定模式）+ setupRouter
├── routes.ts           # 路由配置聚合 / 缓存
├── config/             # base.config（基础配置）、special、sync
├── guard/
│   ├── beforeEachGuards.ts   # 守卫数组 beforeEachGuardsList（进度条/兜底/鉴权）
│   ├── afterEachGuards.ts
│   └── index.ts              # 守卫注册
├── maps/               # 路由地图（按维度分目录，可选）
│   ├── <platform>/     # 示例：admin/ tenant/（按业务域 *.map.ts）
│   └── index.ts        # 编译期按环境变量聚合
└── types.ts
```

新增页面：在对应地图 / 模块路由文件补路由项 + 路由 name 枚举补值，**不另建散落路由文件**。

### 懒加载与布局挂载

页面组件用动态 import；模块容器路由直接引布局组件（挂布局模式见 [admin-layout](./admin-layout-skill.md)）：

```ts
import BlankLayout from '@/layout/BlankLayout.vue';
import { RoutesName } from '@/enums/routes';
import { RoutesAuth } from '@/enums/authKeys';

export const MallModule = {
  [RoutesName.MallModule]: {
    path: '/mall',
    component: BlankLayout,          // 模块容器挂布局
    meta: { title: '商品', auth: RoutesAuth.MallModule },
  },
  [RoutesName.ProductManagement]: {
    path: 'productManagement',
    component: () => import('@/views/mall/ProductManagement/index.vue'),
    meta: { title: '商品管理', auth: RoutesAuth.ProductManagement },
  },
};
```

### meta 字段（约定）

```ts
meta: {
  title: '商品管理',       // 标签页 / 面包屑 / 菜单标题
  auth: 'mall.product',   // 路由权限码（'*' 或缺省 = 放行，见 admin-permission）
  icon: CubeOutline,      // 菜单图标（@vicons，仅模块级）
  keepAlive: true,        // 是否缓存（对接 Layout include）
  hidden: false,          // 是否在菜单隐藏
}
```

### 守卫（guards，★ 数组化组织）

- 守卫逻辑以**独立函数**追加进守卫数组（进度条、未注册路由兜底、消息清理、鉴权……），在 `guard/index.ts` 统一注册；**不在业务页面或散落位置再注册 `router.beforeEach`**。
- 未匹配路由：已登录跳 `403`，未登录按平台跳登录页。
- 路由鉴权与权限码见 [admin-permission-skill](./admin-permission-skill.md)。

```ts
// guard/beforeEachGuards.ts
export const beforeEachGuardsList = [
  startProgress,        // NProgress
  unRegisterHandler,    // 未匹配路由兜底
  routeAuthGuard,       // 鉴权（读 to.meta.auth + hasAuth）
];
```

### 命名路由 + 路径枚举

- 所有路由 `name` 统一走枚举（示例 `RoutesName`），跳转优先 `router.push({ name: RoutesName.Xxx })`。
- **禁硬编码字符串路径**；确需路径时集中定义为常量。

```ts
router.push({ name: RoutesName.UserManagement });   // ✅
router.push('/system/user');                        // ❌ 硬编码
```

## §5 Review Checklist

- [ ] 页面是否全部懒加载（动态 import）？
- [ ] 路由是否登记在对应地图 / 模块文件 + name 枚举？
- [ ] meta 是否声明完整（title / auth）？
- [ ] 路由模式是否与项目锁定值一致（未擅改 hash/history）？
- [ ] 跳转是否用 name 枚举（非硬编码路径）？
- [ ] 403 / 404 / 登录重定向是否兜底（双平台项目分平台登录页）？
- [ ] 新守卫是否追加进守卫数组（未散落注册 `router.beforeEach`）？
