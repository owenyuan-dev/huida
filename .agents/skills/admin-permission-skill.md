---
applicable_flavors: [admin-naive]
---
# Admin Permission Skill

> 管理后台权限规范（路由守卫 + 路由地图权限过滤 + 菜单生成 + 按钮级指令）。§3 项目占位由接入者按实际回填。

## §1 目标

统一权限模型，路由级 / 菜单级 / 按钮级三层权限一致，避免鉴权散落与越权。

## §2 适用场景

- 路由守卫（`src/router/guard/**`）。
- 权限工具（`hasAuth` / `checkAuthAndWarn` / 路由过滤）。
- 权限数据 store（userStore 的权限字段）。
- 按钮级 `v-auth` 指令（`src/directives/auth.ts`）。

## §3 项目占位（接入者填）

- [ ] **权限模型**：RBAC 权限码模型（推荐，后端下发权限码字符串数组）vs 角色枚举 vs ABAC。
- [ ] **权限码集中声明位置**（★ 必填）：示例 `src/enums/authKeys.ts`。多平台后台用多套枚举分治（示例：`RoutesAuth`（租户端）/ `AdminRoutesAuth`（运营端）），权限码格式（示例 `mall.order` / `system:user:add`）。
- [ ] 权限数据存放：userStore 字段（示例 `optAuthList`（按钮/操作权限码，hasAuth 数据源）/ `permList`），持久化方式（示例 pinia-plugin-persistedstate）。
- [ ] 权限码来源接口：登录后由守卫拉取的接口（多平台时各自接口，示例 `getPcPermList` / `getTenantPermList`）。
- [ ] 路由鉴权守卫的当前状态（启用中 / 停用待后端确认权限码完整性——如实记录，勿理想化）。
- [ ] 路由白名单（免鉴权路由 name / 路径清单）。
- [ ] 按钮级指令名（本模板示例用 `v-auth`；若项目已有 `v-permission` 等则沿用）。

## §4 基础规则

### 三层权限

| 层级 | 机制 | 位置 |
|------|------|------|
| 路由级 | 守卫读 `to.meta.auth` + `hasAuth()`，无权限跳 403 | 路由守卫数组 |
| 菜单级 | 路由地图配置按权限码过滤（与路由同源过滤） | 路由过滤工具 + 路由 config |
| 按钮级 | `v-auth` 指令 / `hasAuth()` / `checkAuthAndWarn()` | 组件模板 / 事件处理 |

### 权限码集中管理（★ 核心红线）

- 权限码**一律引用集中声明的枚举常量**（示例 `authKeys.ts`），**禁止散落字符串字面量**——散落字面量在权限码变更时无法全量检索，是越权 / 误拦截的高发原因。

### 按钮级权限

**指令方式**（经 `setupDirectives` 在 main.ts 注册）：
```vue
<n-button v-auth="AuthKeys.XxxAdd" @click="onAdd">新增</n-button>
<!-- 修饰符：v-auth.disabled 置灰禁用；v-auth.hidden 隐藏；默认直接移除元素 -->
```

**函数方式**（不操作 DOM，逻辑判断用）：
```ts
import { hasAuth, checkAuthAndWarn } from '@/utils/auth/authUtils';

if (hasAuth(AuthKeys.XxxExport)) { ... }        // 单码或数组（数组为「任一满足」）
checkAuthAndWarn(AuthKeys.XxxAdd);              // 事件内先校验并 toast「账号无该权限操作」
```

### 菜单 / 路由地图权限过滤（与路由同源）

- 登录后权限接口返回的权限码，经统一过滤函数（示例 `filterRouteConfigByPerm`）过滤路由配置，再合并注册。
- **菜单与可访问路由由同一份过滤结果生成**，保证菜单级与路由级一致；菜单来源决策见 [admin-layout](./admin-layout-skill.md) §4。

### 路由守卫鉴权（见 vue-router-skill §4）

- 守卫以数组组织，鉴权守卫读 `to.meta.auth`（`"*"` 放行），`hasAuth` 不通过则跳 403。
- 未匹配路由：已登录跳 `/403`，未登录按平台跳登录页。
- 白名单：免鉴权路由 name / 路径集中声明。

### 动态路由（后端菜单 → addRoute，若选后端下发）

```ts
async function initDynamicRoutes() {
  const menus = await api.getMenus();            // 后端返回菜单树（含 component 路径 / meta）
  const dynamic = transformMenusToRoutes(menus); // 转换为 route[]
  dynamic.forEach(r => router.addRoute('layout', r));
}
```
- `component` 字段用懒加载映射表（后端返回字符串路径，前端 `() => import(\`@/views/\${path}.vue\`)`）。
- 加载完成前用全局 loading 拦截，避免路由还没注入就跳转。

### 权限缓存

- 登录后权限数据写入 userStore 并持久化，刷新不丢。
- 刷新时从持久化恢复 + 重新 initDynamicRoutes（避免刷新丢路由）。

### 403 处理

- 无权限路由跳转 403 页（不白屏）。
- 无权限按钮按修饰符禁用 / 隐藏 / 移除。

## §5 Review Checklist

- [ ] 权限码是否全部引用集中枚举常量（未散落字符串字面量）？
- [ ] 路由守卫改动是否在守卫数组内追加 / 修改（未另起 `router.beforeEach` 散落注册）？
- [ ] 菜单过滤与路由过滤是否同源（同一份过滤结果）？
- [ ] 按钮级是否统一用 v-auth 指令或 hasAuth / checkAuthAndWarn？
- [ ] 403 / 无权限是否兜底（不白屏 / 不越权）？
- [ ] 权限数据是否走 userStore（持久化，刷新不丢）？
- [ ] 多平台后台权限码是否各自对应（多套枚举分治，未混用）？
