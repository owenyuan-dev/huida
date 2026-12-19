# Huida 管理接口 BFF 化（Proposal）

> 变更标识：`h1-admin-bff`
> 状态：`READY FOR REVIEW`
> 创建时间：2026-12-19
> 风险等级：High Risk（管理鉴权边界）
> 关联计划：`gongzuo/04-project-portfolios/2026-12-18-huida-monoops-fix-plan.md`（后续安全优化 1）

## 1. 问题

知识库、文档、线索、评测等管理请求此前由浏览器直连 FastAPI，并携带 `X-Admin-Key`。该共享密钥存于 localStorage，权限模型与 JWT 体系分叉。

## 2. 方案

- 新增 Java `AdminProxyController`：
  - 路径 `/api/gateway/admin/**`，强制 Bearer JWT；
  - 仅允许 `kbs/documents/contact/logs/optimization/eval/cache/debug` 白名单；
  - 管理员/运营主管可访问管理路径；`/logs/{id}/feedback` 允许任意已登录用户；
  - 服务端注入 `X-Admin-Key` 与身份头，浏览器不再持有该密钥；
  - 响应体按 `byte[]` 缓冲转发（管理响应体积小）。
- Web `api/rag.ts`：有网关会话时管理请求走 BFF；无网关会话保留直连作为开发回退。
- 线索页移除 Admin Key 提示；系统设置页将 Admin Key 标记为应急直连凭证。
- 新增 `e2e/admin-bff.spec.ts`：清除浏览器 Admin Key 后验证知识库、线索、评测页面正常。

## 3. 验收

- 网关代理 GET `/kbs`、`/contact`、`/eval/summary` 200 且响应体完整。
- 多部分上传经 BFF 成功，文档可经 BFF 删除。
- 浏览器 E2E：无 `huida_admin_key` 时管理页面正常。
- `mvn test`、`vue-tsc`、`vite build` 通过。
