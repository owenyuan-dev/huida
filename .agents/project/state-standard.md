# State Standard

> 来源：`docs/guide/06-http-and-store.md`、`CLAUDE.md`、`src/store/CLAUDE.md`
> 最后校准：2026-06-30

## 状态管理

项目使用 Pinia，store 目录为 `src/store/`（当前约 15 个 store，命名空间见 `src/enum/stores.ts`）。新增 store 应沿用 composition API 风格。

## <BUSINESS_DOMAINS> 归属

适合进入全局 store：

- token、用户信息、应用就绪状态。
- IM 用户凭证、消息列表、未读状态。
- 邀请码、优惠券口令、钱包配置（`src/store/walletConfig.ts`，虚拟账户资金配置）。
- 跨页面、跨模块共享的业务状态。

不适合进入全局 store：

- 页面私有 loading、弹窗显隐、表单临时状态。
- 可由接口重新拉取的派生数据。
- 单页面或单组件内部状态。

## 持久化

持久化由 `src/store/<STORE_LAYER>.ts` 统一插件管理。

关键事实：

- 存储 key 带项目前缀：`${project}_${storeId}`。
- 同一设备切换项目不串数据。
- `token`、`user` 属自行管理持久化的 store，插件跳过。

## 新增 <BUSINESS_DOMAINS> 约定

1. 在 `src/enum/stores.ts` 增加 store 名称，避免硬编码字符串。
2. 在 `src/store/{name}.ts` 定义 store。
3. 明确是否需要 `persist`，默认不持久化。
4. 在 `src/store/index.ts` 统一导出。

## 登录态与重置

- token 过期链路由 HTTP 层和 authService 协调。
- 登录/登出、认证恢复、IM 初始化与 `src/App.vue`、`src/services/authService.ts`、`src/<MODULES>/<BUSINESS_DOMAINS>/hooks/useIMLogin.ts`（随 IM 业务迁入 <BUSINESS_DOMAINS> 模块）相关。
- 涉及 token/user/store 清理的变更必须标记 High Risk。

## 规则引用

- <BUSINESS_DOMAINS> 层级和状态归属红线见 `.agents/rules/project-rules.md`。
- token / user / request / storage / store 公共链路风险见 `.agents/rules/high-risk-rules.md`。

本文件只记录 Pinia、<STORE_LAYER>、store 组织方式等项目事实；禁止事项以 rules 为准，避免重复维护。
