# Phase 2 & 3 安全、契约与前端挂件踩坑沉淀

> 归属：`huida-v2-roadmap`（Phase 2–4 独立审查与修复沉淀）

## 1. MCP Tool 权限严禁暴露为 LLM 参数
- **踩坑**：若 `get_order_detail(order_no, allowed_departments)` 将 `allowed_departments` 或 `requester` 设为 Tool 函数参数，LLM 在 Prompt Injection 下可直接传入 `["*"]` 提权。
- **解法**：所有 MCP Tool 仅接收业务参数（`order_no` / `keyword` / `reason`），鉴权上下文由服务端 `ContextVar[McpCallerContext | None]`（默认值必须为 `None`，防 Ruff `B039`）在受信任调用边界注入。

## 2. Java / Vue 契约与 ECharts 生命周期
- **登录响应对齐**：Java `AuthController` 同时返回扁平字段与 `user` 对象并显式携带 `can_approve`；前端 `normalizeUserProfile` 兼容 snake_case 与 camelCase，防止 `/auth/me`（Java record）字段漂移导致审批按钮静默隐藏。
- **ECharts `chart_spec` 与 `KeepAlive`**：Python `build_chart_spec()` 返回 `series: [{ name, data }]`（非扁平 `values`）；Vue 中 `chartEl` 随 `v-else` 卸载重建时必须 `watch(chartEl)` 及时 `dispose()` 旧实例，避免画到 detached DOM；`<KeepAlive>` 路由必须同时在 `onDeactivated` 中止 SSE 与轮询定时器，并在 `onActivated` 刷新登录态。

## 3. Shadow DOM Widget 三大红线
- **Vue 3 响应式丢失**：`messages.value.push(rawObj)` 后继续修改局部 `rawObj` 不会触发 Proxy 更新；必须 `const msg = reactive<WidgetMessage>({...})` 再 push。
- **ShadowRoot CSS 打包**：`<script setup>` 顶层 `import 'xxx.css'` 不会注入 Vue Custom Element ShadowRoot，必须用 `?inline` 导入后传入 `defineCustomElement(App, { styles: [...] })`，打包产出零外置 CSS 的单文件 UMD。
- **XSS 与密钥泄露**：Shadow DOM 不隔离 JS 执行，所有 `v-html`（含 `ThinkingBlock` 与 `ChatMessageList`）必须关闭 `MarkdownIt({ html: false })` 并经 `DOMPurify.sanitize`；`widgetKey` / `bearerToken` 仅通过内存 JS 属性传递，禁止写入明文 DOM Attribute。

## 4. pnpm v11 `allowBuilds` 与离线 Langfuse
- pnpm v11 废弃了 `package.json` 的 `pnpm.onlyBuiltDependencies`，改在 `pnpm-workspace.yaml` 写 `allowBuilds: { esbuild: true }`。
- 企业私有化场景 `Settings.langfuse_host` 默认必须指向内网 `http://127.0.0.1:3000`（严禁默认公有云 `us.cloud.langfuse.com`），且健康检查使用 `importlib.util.find_spec` 无副作用探测，避免每次探针泄漏后台线程。
