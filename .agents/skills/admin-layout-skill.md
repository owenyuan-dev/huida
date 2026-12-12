---
applicable_flavors: [admin-naive]
---
# Admin Layout Skill

> 管理后台全局 Layout（主框架 / 多标签 / 表单 / 详情 / 抽屉 / 树形布局）规范。§3 项目占位由接入者按实际回填。

## §1 目标

统一后台 Layout 结构，菜单 / 头部 / 多标签与路由表联动，业务页与 Layout 解耦。

## §2 适用场景

- 全局 Layout 组件目录（项目实际为 `src/layout/`（单数）或 `src/layouts/`，§3 确认后全文统一，勿混用）。

## §3 项目占位（接入者填）

- [ ] **Layout 目录名**：`src/layout/`（单数）还是 `src/layouts/`。
- [ ] **布局清单**：项目实际提供的布局组件及适用场景（参考 §4 选型表，按实际裁剪 / 增补）。
- [ ] **菜单数据来源**：路由表 `meta` 生成（推荐起步）vs 后端下发（动态权限菜单），见 §4 决策表。
- [ ] 标签页（Tabs）是否启用 + 关闭策略（允许关闭 / 固定首页 / 最大数量）。
- [ ] keep-alive 缓存清单（哪些路由 `meta.keepAlive` 为 true）。
- [ ] 折叠状态持久化（localStorage key 或 store）。
- [ ] 响应式断点（移动端是否折叠侧栏）。

## §4 基础规则

### 路由挂布局（推荐模式）

Layout 由路由地图的**模块级路由 `component`** 挂载，业务页面只作为子路由 / 页面组件出现：

```ts
// 模块容器路由挂布局，子路由为业务页
[RoutesName.MallModule]: {
  path: '/mall',
  component: BlankLayout,          // 或 () => import('@/layout/MainLayout/index.vue')
  meta: { title: '商品', auth: RoutesAuth.MallModule, icon: CubeOutline },
},
[RoutesName.ProductManagement]: {
  path: 'productManagement',
  component: () => import('@/views/mall/ProductManagement/index.vue'),
  meta: { title: '商品管理' },
},
```

### 布局选型表（参考清单）

| 布局 | 适用 |
|------|------|
| `MainLayout` | 系统主框架（侧栏菜单 + 头部） |
| `MultipleTabsLayout` | 多标签框架（页签复用场景；多平台后台可各有独立入口页） |
| `BlankLayout` | 登录、注册、模块容器等无侧栏全屏页 |
| `FormLayout` | 新建 / 编辑表单页 |
| `DetailLayout` | 详情页 |
| `DrawerLayout` | 抽屉式页面 |
| `TabsLayout` | 页内标签切换 |
| `TreeLayout` | 左树右表 |

### 菜单来源决策

| 方案 | 适用 | 实现 |
|------|------|------|
| 路由表生成（推荐起步） | 菜单与前端路由一一对应 | 遍历路由地图，过滤 `meta.hidden`，按 `meta.title/icon` 渲染 |
| 后端下发 | 动态权限菜单 | 登录后拉取菜单树 → 权限过滤 → `router.addRoute` 注册 + 渲染菜单（见 [admin-permission](./admin-permission-skill.md)） |

两者可共存：静态路由表生成一级菜单 + 后端下发二级权限菜单。

### 菜单 / 面包屑与路由同源（★）

- 菜单与路由**同源**：由路由地图（`meta.title` / `meta.icon`）经权限过滤生成。**改菜单 = 改路由地图 meta，不另建菜单配置数组**（两份菜单必然漂移）。
- 面包屑由 `to.matched` 的 `meta.title` 链生成（过滤无 title 的）。

### 标签页（Tabs，若启用）

- 维护 `openTabs`（store），路由 `beforeEach` 时 push（去重）。
- 关闭：从 openTabs 移除 + 若关闭当前页则跳转相邻 tab。
- keep-alive 的 `include` 绑 openTabs 的 route name。

### Layout 与业务页解耦

- 业务页只关心内容，不引用 Layout（Layout 由路由的父级 `component` 注入）。
- 头部 / 菜单逻辑在 Layout 的 `components/` 内维护，**业务页不反向引用 Layout 内部组件**。
- 全屏页（登录 / 404）用 `BlankLayout`。
- 新增布局样式优先复用既有 Layout 组件与插槽，**不复制一份 Layout**。

## §5 Review Checklist

- [ ] 页面是否挂到了正确维度（平台/项目）的路由地图 + 合适的 Layout？
- [ ] 菜单改动是否通过路由地图 meta（而非另建菜单配置）？
- [ ] 业务页是否未引用 Layout 内部组件？
- [ ] 全屏页（登录 / 注册）是否用 BlankLayout（不带侧栏）？
- [ ] 标签页关闭 / keep-alive / 缓存清单是否匹配？
- [ ] 折叠状态是否持久化？
- [ ] 多平台后台是否各自验证（多标签布局的独立入口页）？
