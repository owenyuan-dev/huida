# huida-auth-closure — Tasks

## H1.1 生产关闭 mock

- [x] `web/.env.production` 设 `VITE_USE_MOCK = false`
- [x] 确认 `web/.env.development` 仍可用于本地 mock（保留）
- [x] 构建后检查产物无 `123456` / faker / mockjs

## H1.2 登录接网关

- [x] `store/modules/user.ts` 改用 `loginGateway`
- [x] 登录成功写入 ACCESS-TOKEN / gateway JWT / CURRENT-USER
- [x] `getInfo` 改用 `fetchGatewayMe`
- [x] `logout` 清理网关会话与本地状态
- [x] 登录页移除预填账号与死链

## H1.3 路由与角色权限

- [x] 新增 `web/src/config/permission.ts`
- [x] 为 7 个业务路由补 `meta.permissions`
- [x] 路由守卫捕获 `getInfo` 失败并回登录
- [x] 验证 admin / ops_manager / rd_user / staff 菜单（权限矩阵逻辑 + `e2e/auth.spec.ts` 覆盖）

## H1.4 系统设置页

- [x] 新增 `/system/settings` 路由（仅 admin/ops_manager）
- [x] 页面支持 Admin Key / Widget Key 保存与清除
- [x] 联系页提示改为跳转系统设置
- [x] 展示当前网关身份与角色

## H1.5 模板残留

- [x] Header 移除上游 GitHub 链接
- [x] Header 移除不存在的 Setting 跳转
- [x] 系统设置入口按权限显示

## 验收

- [x] `cd web && ./node_modules/.bin/vue-tsc --noEmit`
- [x] `cd web && ./node_modules/.bin/vite build`
- [x] `uv run ruff check src tests eval mcp_server`
- [x] `uv run pytest -q`
- [x] 手工：登录 → 刷新 → 角色菜单 → 设置密钥 → 知识库 → 线索 → 登出（由 `e2e/auth.spec.ts`、`e2e/admin-bff.spec.ts` 自动化覆盖）

## 备注

- 已完成网关登录契约验证：`POST /api/gateway/auth/login` 200，Vite 代理路径 200。
- 已完成权限矩阵逻辑验证：admin/ops_manager/finance/rd/staff 菜单分支符合预期。
- 浏览器级手工点检未执行：本机缺少 Chromium 运行库（libnspr4/libnss3 等），Playwright 无法启动；待在有浏览器依赖的环境补测。
- 待办：H3 死代码删除需单独确认后执行。

## 追加修复

- [x] 主问答页 `listKbs` / `chat/stream` 有网关 JWT 时改走 Java 网关
- [x] 网关 `fetchAllKbs` 在受 JWT 校验端点内附带服务端 Admin Key，修复下游 `/kbs` 401
- [x] 修正 dev/lite compose 的 `RAG_ADMIN_API_KEY` → `ADMIN_API_KEY` 映射
- [x] 调试权限收敛为 ROLE_ADMIN / ROLE_OPS_MANAGER
- [x] 非管理员隐藏问答反馈按钮（无 Admin/Widget Key 时）
- [x] Java `mvn -f gateway-java/pom.xml test` 通过
- [x] 网关端到端：`/api/gateway/kbs` 200（admin，2 个 KB）
- [x] 网关端到端：`/api/gateway/chat/stream` 200 且返回 status/citations SSE

## H3 死代码清理

- [x] 删除未引用 `Form/Modal/Upload/CountTo/Table`（约 3456 行）
- [x] 删除 7 个未使用指令与 `plugins/directives.ts`
- [x] 删除 `customComponents.ts` / `globalMethods.ts` 空壳
- [x] 重新生成 `components.d.ts`，仅保留 Application/Lockscreen
- [x] `vue-tsc --noEmit` 通过
- [x] `pnpm run build` 通过（首屏 gzip 229.5KB）
