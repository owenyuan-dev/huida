---
name: vue3-typescript-skill
description: Use when building, refactoring, or reviewing Vue 3.4/3.5+ TypeScript components, composables, Pinia stores, Vue Router guards, or Shadow DOM embeddable Vue widgets. Prevents reactivity loss, memory leaks, and host-page CSS leakage.
metadata:
  applicable_flavors: "vue-admin,fullstack"
---

# Vue 3.5+ & TypeScript 核心工程规范

## 1. 组件写法与响应式红线

1. **统一 `<script setup lang="ts">`**
   - Props 使用类型声明 `defineProps<{ ... }>()` + 响应式 Props 解构或 `withDefaults`；Emits 使用类型元组 `defineEmits<{ change: [id: string] }>()`；双向绑定优先 `defineModel<T>()`。
   - 禁止混用 Options API，禁止 `any` / `as any`；后端雪花/长整数 ID 全链路统一 `string`。
2. **严防响应式丢失**
   - 禁止直接解构 `reactive()` 对象或 Pinia store 状态（需用 `storeToRefs(store)` 或 `toRefs()`）；
   - 向 `ref<T[]>([])` 推入对象后，若后续在异步/SSE 回调中原地修改该局部引用，必须先用 `reactive(obj)` 包裹后再 `push`（否则原地修改绕过 Proxy 丢失响应性）；
   - 派生状态一律使用 `computed()`，严禁用 `watch` 手动同步另一个 `ref`（除非触发异步副作用或外部同步）。
3. **副作用对称清理与 `<KeepAlive>` 边界**
   - `onMounted` / `watchEffect` 中注册的定时器、DOM 监听、`ResizeObserver`、SSE `AbortController` 必须在 `onUnmounted` 或 `onWatcherCleanup` 中释放；
   - `<KeepAlive>` 缓存页面切离路由时**不会触发 `onUnmounted`**，必须在 `onDeactivated` 中止 SSE 与轮询定时器、在 `onActivated` 刷新会话状态，并在 `finally` 中核对 `activeAbort === controller` 防止并发重置竞态；
   - 条件渲染（`v-if` / `v-else`）卸载重建 ECharts / Canvas 容器时，须通过 `watch(elRef)` 主动 `dispose()` 旧实例并释放 `ResizeObserver`，防止绘入 detached DOM。
4. **模板与性能边界**
   - `v-for` 必须绑定稳定业务唯一 `:key`（禁 `index`），禁止与 `v-if` 写在同一节点；
   - 大列表/富文本/Markdown/图表渲染节点做好错误兜底与 `shallowRef` 隔离，避免整页卡顿或白屏。

## 2. Pinia 与 Composables 分层

- **Pinia Store（Setup 语法优先）**：只存跨页面共享状态（用户会话、权限菜单、全局字典/主题）；页面局部筛选、分页与弹窗状态留在页面或 `useXxx` composable 内。
- **单一数据源**：服务端列表与详情数据通过统一请求层（Alova / Axios）获取与缓存失效，禁止在多个 Store 里拷贝同一份实体导致脏数据。

## 3. 可嵌入 Web Widget（Shadow DOM 隔离红线）

开发可一行脚本嵌入第三方宿主页面的 Vue 挂件时：
- **样式完全隔离与单文件注入**：根容器挂载在 Shadow DOM（`attachShadow({ mode: 'open' })`）内；在 Vue Custom Element 中，`<script setup>` 顶层 `import '*.css'` 不会自动注入 ShadowRoot，必须用 `?inline` 导入后传入 `defineCustomElement(App, { styles: [...] })`，产出零外置 CSS 污染的独立构建产物。
- **XSS 与凭据红线（Shadow DOM 不隔离 JS）**：Shadow DOM 仅隔离样式而不隔离脚本执行，所有 `v-html`（含 Markdown 与思考过程区）必须关闭原始 HTML 解析并经 `DOMPurify.sanitize` 净化；宿主传入的 `token` / `apiKey` 仅通过内存 JS 属性传递，**严禁写入明文 DOM Attribute**。
- **事件与弹窗收敛**：Teleport / 弹窗 / Toast 挂载目标指向 ShadowRoot 内部容器而非 `body`；宿主传入的配置做严格边界校验，流式请求卸载时调用 `AbortController.abort()`。
- **体积与零冲突**：避免向 `window` 挂多余全局变量（仅暴露单一命名空间入口）；打包产物通过 `vue-tsc --noEmit` 与体积检查。

## 4. 自检清单

- [ ] 新增 `.vue` 是否全部采用 `<script setup lang="ts">` 且无 `any`？
- [ ] Pinia 状态解构是否使用了 `storeToRefs`，流式推入列表的对象是否避免原地改裸对象？
- [ ] `watch` / SSE / 定时器 / ECharts 是否在 `onUnmounted` 与 `<KeepAlive>` `onDeactivated` 中对称清理？
- [ ] 嵌入式 Widget 是否通过 `?inline` 注入 ShadowRoot、对全部 `v-html` 做 `DOMPurify` 净化且未将密钥写入 DOM Attribute？
