# Huida 管理台认证与权限闭环（Proposal）

> 变更标识：`huida-auth-closure`
> 状态：`IMPLEMENTED — 待人工点检`
> 创建时间：2026-12-18
> 风险等级：**High Risk**（认证、路由权限、生产构建配置）
> 关联计划：`gongzuo/04-project-portfolios/2026-12-18-huida-monoops-fix-plan.md`（H0 = A：企业内控台）

## 1. 背景

当前管理台存在三套并存的鉴权路径：

1. 模板 mock 登录：`web/src/api/system/user.ts` 走 `/api/login`、`/api/admin_info`，生产 `.env.production` 仍开启 `VITE_USE_MOCK=true`。
2. Agent 网关登录：`web/src/api/agent.ts` 调 `/gateway-api/api/gateway/auth/login`，签发 JWT。
3. FastAPI Admin Key：知识库、文档、线索、评测等直连接口通过 `X-Admin-Key` 校验。

结果是：管理台“看似登录成功”，但真实管理操作仍需手工写入 `huida_admin_key`，流程不闭环；同时生产公开入口暴露 mock 登录页。

## 2. 目标

- 管理台统一使用 Java 网关 JWT 登录与会话。
- 基于 JWT 中的 `role` 派生前端菜单权限，不同角色只看到可访问页面。
- 生产构建关闭 mock；mock 仅保留开发环境。
- Admin Key 作为 FastAPI 直连管理接口的**过渡凭证**，改为设置页受控输入，移除控制台教程。
- 清理登录页演示凭据、死链与模板残留跳转。

## 3. 非目标

- 不改造 Java 网关为知识库/线索/评测的全量 BFF 代理。
- 不在本轮为 FastAPI 增加 JWT 校验（后续单独变更）。
- 不执行 H3 死代码目录删除（需单独确认）。
- 不补全 i18n（H4）。

## 4. 方案

### 4.1 登录与会话

- `store/modules/user.ts` 改为调用 `loginGateway` / `fetchGatewayMe`。
- 登录成功同时写入：
  - `ACCESS-TOKEN`（路由守卫与 alova 兼容）
  - `huida_gateway_jwt`（Agent 流式与网关请求）
  - `CURRENT-USER`（用户信息）
- `logout` 同时清理以上存储与权限。

### 4.2 权限模型

新增 `web/src/config/permission.ts`：

| 角色 | 可见能力 |
| :--- | :--- |
| ROLE_ADMIN | 全部 |
| ROLE_OPS_MANAGER | 问答、知识库、检索调试、评测、线索、Agent、审批、系统凭证 |
| ROLE_FINANCE | 问答、Agent、审批 |
| ROLE_RD | 问答、检索调试、Agent |
| ROLE_OPS | 问答、检索调试、Agent |
| ROLE_STAFF / ROLE_GUEST | 问答 |

路由 `meta.permissions` 与权限值一一对应；`asyncRoute` 现有过滤逻辑不改。

### 4.3 Admin Key 过渡方案

- 新增 `/system/settings` 页面（仅 `system:credentials` 可见）。
- 页面提供 Admin API Key、Widget API Key 的输入、保存、清除与状态展示。
- 联系页的“控制台写入”提示改为跳转系统设置。
- 在页面明确提示：该密钥为直连 FastAPI 的过渡凭证，后续由网关 BFF 替代；密钥只存浏览器 localStorage，需定期轮换。

### 4.4 登录页与模板残留

- 移除预填 `admin/123456`。
- 移除无效“忘记密码/注册/社交登录/记住我”。
- 移除 Header 上游 GitHub 链接与不存在的 `Setting` 跳转；系统设置入口按权限显示。

## 5. 验收

- 生产构建 `VITE_USE_MOCK=false`，构建产物不含 mock 登录凭据。
- 使用 `admin/123456`（本地网关演示账号）可登录，刷新保持会话。
- `rd_user`、`staff` 等角色菜单按上表收敛。
- 知识库/线索/评测在设置页填入 Admin Key 后可正常使用，无需开发者工具。
- `vue-tsc`、`vite build`、`ruff`、`pytest` 通过。

## 6. 回滚

- 生产 mock 开关可通过环境变量回退（仅应急）。
- 登录改造按文件可 `git revert`；保留 `api/system/user.ts` 到确认稳定后再删。
- 系统设置页为新增路由，可单独下线。

## 7. 后续

- `huida-api-gateway-bff`：知识库/线索/评测经 Java 网关代理并校验 JWT。
- `huida-frontend-tests`：登录、角色菜单、上传、问答、审批的 Playwright 冒烟。
