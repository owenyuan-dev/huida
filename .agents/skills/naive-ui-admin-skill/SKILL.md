---
name: naive-ui-admin-skill
description: Use when building, refactoring, or reviewing Vue 3 + Naive UI admin panels, CRUD data tables, permission guards, dynamic routes, or Alova/Axios API request layers.
metadata:
  applicable_flavors: "vue-admin,fullstack"
---

# Naive UI 中后台与请求层工程规范

## 1. 请求层与契约收敛（Alova / Axios）

- **唯一请求出口**：所有业务 API 必须经过项目统一请求层（如 Alova 实例或封装的 Axios client），严禁在页面/组件内直接裸调 `fetch` / `axios.get` 绕过鉴权、租户头与统一错误提示。
- **401 并发刷新单飞**：Access Token 过期时仅允许单次刷新请求，队列内并发请求等待刷新完成后重试；刷新失败清空会话并跳登录页，严禁无限重试死循环。
- **API 模块类型完备**：每个接口显式声明 `Req` 与 `Resp` 类型，与后端契约（OpenAPI / Pydantic / DTO）字段严格对齐；禁止 `Record<string, any>` 糊弄。

## 2. Naive UI 高频组件红线

1. **Provider 作用域**：全局消息/弹窗/通知（`useMessage` / `useDialog` / `useNotification`）在组件外调用须通过 `createDiscreteApi` 或启动期挂载的统一桥接，严禁在普通 `.ts` 模块顶层直接调 `useMessage()` 触发注入报错。
2. **表格（`NDataTable`）与列表页**：
   - 列定义中操作按钮与状态标签统一抽为清晰 `render` / 独立组件，表格必须显式配置 `:loading`、`remote` 分页与 `:scroll-x` 防窄屏挤爆；
   - 删除/停用/审批等高危操作必须配二次确认（`dialog.warning`）+ `loading` 防连点，提交成功后自动刷新列表与统计。
3. **表单（`NForm`）与弹窗（`NModal` / `NDrawer`）**：
   - 提交前必须 `await formRef.value?.validate()`；表单关闭或切换编辑对象时重置状态与校验提示，防止旧数据残留串行；
   - 覆盖完整异步四态：**加载骨架/Loading、空态引导、错误态可重试、正常态**。

## 3. 路由与权限边界

- **前端权限仅做体验裁剪，安全边界在后端**：路由守卫（`router.beforeEach`）和按钮权限指令只负责菜单与控件显隐，严禁假定隐藏按钮等于接口安全。
- **动态路由幂等与防死循环**：刷新页面拉取权限路由后使用 `next({ ...to, replace: true })`，并做好失败兜底跳转登录页，防止无权限时陷入无限重定向。

## 4. 自检清单

- [ ] 新增接口是否全部经由项目统一请求层并带完整 TS 类型？
- [ ] 表单提交与危险操作是否具备校验、二次确认与 `loading` 防重复提交？
- [ ] 表格列与弹窗在 `1280px` 视口下是否无横向溢出或按钮遮挡？
