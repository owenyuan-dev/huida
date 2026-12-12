# Folder Structure

> 来源：代码目录、`CLAUDE.md`、`config/sub-packages.ts`（模块单一事实源）
> 最后校准：2026-07-07

## 根目录

| 路径 | 职责 |
| --- | --- |
| `src/` | 主应用源码 |
| `config/` | 多项目配置系统（`projects/{saas,<PROJECT_NAMES>}/` + `sub-packages.ts` 模块单一事实源 + `theme-presets.ts` 8 套预设） |
| `env/` | 通用环境、分环境、自动生成项目环境（`.env.project`） |
| `scripts/` | 开发、构建、静态服务、配置生成、schema codegen 脚本 |
| `vite-plugins/` | Vite 自定义插件集（项目覆盖 / 资源同步 / 主题守卫等） |
| `docs/guide/` | 跨端工程主线文档（26+ 篇） |
| `.agents/` | AI workflows、skills、rules、project、templates、sdd、plans |

## src 目录

| 路径 | 职责 |
| --- | --- |
| `src/pages/` | 主包页面，只放启动必需和高频入口（含 WebView 协议页等公共页） |
| `src/<MODULES>/` | 业务模块（7 个，见下表） |
| `src/components/` | 跨模块、跨业务域复用组件 |
| `src/hooks/` | 全局复用 hooks（禁用 `src/composables`） |
| `src/api/` | API 函数定义（<HTTP_LIB>） |
| `src/http/` | <HTTP_LIB> 请求实例 |
| `src/store/` | Pinia store（<STORE_LAYER> 持久化；目录名单复数按项目登记统一：uni 惯例 `src/store`，部分 admin 项目用 `src/stores/modules`，全项目勿混用） |
| `src/services/` | 业务服务编排（认证 / IM / 埋点 track / 分享 / 微信SDK） |
| `src/schema/` | 配置驱动渲染（blockRegistry 三层字段 + codegen 生成覆盖页 `index.<project>.vue`） |
| `src/config/` | 运行时配置（主题 / API / 图片路径） |
| `src/utils/` | 通用工具与 nativeBridge |
| `src/typings/` | 手写业务类型 |
| `src/type/` | 部分领域手写类型（`home/`、`material/`、`userProject/`、`pagination.ts`、`user.d.ts`，历史遗留与 `src/typings/` 并存，新类型优先用 `src/typings/`） |
| `src/types/` | 自动生成类型，禁手改 |
| `src/enum/` | 全局枚举（含 StoreName 命名空间） |
| `src/style/` | 全局样式（`_theme.scss` 封闭色板 + `_tokens.scss` `$ui-*` 别名） |
| `src/layouts/` | 布局组件（default.vue slot 透传） |
| `src/tabbar/` | 自定义底部导航栏 |
| `src/<MODULES>/<BUSINESS_DOMAINS>/<THIRD_PARTY_IM_SDK>/` | 腾讯云 IM UI 组件（第三方，禁手改，2026-07-05 由主包 `src/<THIRD_PARTY_IM_SDK>/` 迁入 <BUSINESS_DOMAINS> 模块） |
| `src/uni_modules/` | <FRAMEWORK> 插件 |

## 模块

> 单一事实源：`config/sub-packages.ts` 的 `ALL_<MODULES>`（7 项）。LiveBroadcast 于 2026-07-05 合并入 <BUSINESS_DOMAINS>，不再独立；<BUSINESS_DOMAINS> 于 2026-07-05 新增（共享静态资源，不可裁剪）。

| 模块 | 职责 |
| --- | --- |
| `<BUSINESS_DOMAINS>` | 商城、商品、订单、支付、售后 |
| `<BUSINESS_DOMAINS>` | 直播间与 <THIRD_PARTY_LIVE_SDK> Lite 集成（含直播广场 / 直播数据 / 我的直播，原 LiveBroadcast 已并入） |
| `<BUSINESS_DOMAINS>` | 短视频、文章等内容详情 |
| `<BUSINESS_DOMAINS>` | 个人中心、账户、收藏、用户侧订单（后台能力已迁出至 <BUSINESS_DOMAINS>） |
| `<BUSINESS_DOMAINS>` | 门店后台：直播运营、核销、客户、员工、营销管理（2026-07-05 从 <BUSINESS_DOMAINS> 拆分 19 页） |
| `<BUSINESS_DOMAINS>` | IM 通讯：好友、群聊、通讯录、素材库、通知 |
| `<BUSINESS_DOMAINS>` | 共享静态资源模块（lite-chat.js 等），配合 `scripts/vendors` + `src/utils/vendors/createVendorLoader` 实现主包异步加载 SDK，不可裁剪（所有项目默认包含） |

## 归属规则

- 单页面组件 / hooks / types 放页面目录内。
- 同一模块多页面复用放对应模块 `components/`、`hooks/`、`utils/`。
- 跨业务稳定复用才放 `src/components/`、`src/hooks/`、`src/utils/`。
- 不跨模块引用其他模块私有资源。

## 生成文件

生成文件边界以 `.agents/rules/generated-files-rules.md` 为准。本文件只记录常见源头映射：

- 页面和模块：`<路由配置源>`（模块清单读 `config/sub-packages.ts`）
- Manifest：`<应用配置源>`
- 接口生成类型：OpenAPI 来源 + `pnpm openapi`
- 项目环境：项目选择脚本或 `pnpm dev:project`
- schema 覆盖页：`src/schema/blocks.ts` 注册 block + `pnpm gen:schema-page` 生成覆盖页 `index.<project>.vue`
- 配置包资源：`config/projects/{name}/assets/` + `pnpm sync:assets` 同步到 `src/static/{name}/`
