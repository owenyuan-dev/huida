# High Risk Files（高风险文件清单）

> **单一源**：高风险业务链路与输出要求见 `.agents/rules/high-risk-rules.md`。本文件只补充本项目**实际文件路径**，供 Hook matcher 与脚本扫描使用，不重复定义规则。
>
> 本文件是 shared 层通用骨架（文件路径用占位符）。接入后按 [CHECKLIST](../../CHECKLIST.md) 把占位符替换为本项目实际高风险文件；分域表格骨架保留，条目按业务裁剪。

## 高风险业务链路（引自 high-risk-rules.md）

登录/注册/认证/权限 · 支付/订单/退款/钱包/优惠券 · 上传/定位/消息推送 · `<BUSINESS_DOMAINS>` 核心业务链路（如直播间/课程房间/交易链路/营销管理）· 全局 request/token/storage/store · 路由拦截/公共组件/平台 adapter/nativeBridge · `config/projects/*`/环境变量/构建和发布脚本。

涉及以上链路的变更必须：标记 High Risk + 输出 Impact Scope / Platform Risks / Tests / Human Review Focus + 判断是否需要 SDD proposal/tasks/spec delta。

## 本项目高风险文件路径

> 以下文件改动命中时，Hook 应提示「标记 High Risk + 人工复核 + 检查 SDD change-id」。
>
> <!-- 接入者：把下列表格中的占位符替换为本项目实际高风险文件路径。分域骨架保留，条目按业务裁剪。 -->

### 全局请求 / 认证 / 存储

| 文件 | 风险点 |
|------|--------|
| `<HTTP_LAYER>` | 全局请求实例、拦截器、token 注入 |
| 认证 service（如 `src/services/authService.ts`） | 认证业务逻辑 |
| token store（如 `src/store/token.ts`） | token 状态、过期判断 |
| `src/store/<STORE_LAYER>.ts` | 持久化插件、租户/项目隔离前缀 |
| 平台桥接层（如 `src/utils/nativeBridge/`，uni-app flavor） | 原生桥接（database/io/navigator） |

### 路由 / 权限拦截

| 文件 | 风险点 |
|------|--------|
| 路由拦截（如 `src/router/interceptor.ts`） | 登录鉴权、黑/白名单策略 |
| 路由拦截配置（如 `src/router/config.ts`） | 拦截策略配置 |

### 高风险业务 Store / Service

<!-- 接入者替换为本项目实际高风险业务 Store / Service；以下为常见范本，按业务裁剪。 -->

| 文件 | 风险点 |
|------|--------|
| 用户 store（如 `src/store/user.ts`） | 用户信息 |
| 钱包/虚拟账户 store | 钱包余额、虚拟账户 |
| 邀请/口令相关 store | 邀请关系、口令解析 |
| 通用支付 hook（如 `src/hooks/usePay.ts`） | 多平台支付编排 |
| 第三方 SDK 服务（微信/支付宝/华为等） | APP 端原生 SDK（支付/分享） |
| 第三方 IM 服务（如 `src/services/imService.ts`） | IM 登录/健康管理 |

### 生成文件源头（禁手改）

<!-- 完整生成文件清单与生成方式见 `.agents/rules/generated-files-rules.md`；本表只列与高风险链路相关的生成源头。 -->

| 文件 | 生成方式 |
|------|----------|
| `src/<路由配置>` | `<路由配置源>` 生成 |
| `src/<应用配置>` | `<应用配置源>` 生成 |
| `src/types/` | OpenAPI（`pnpm openapi` 或等价命令）生成 |
| `env/.env.project` | 项目选择脚本生成 |
| App 平台预处理产物（如 `src/Info.plist` / `src/androidPrivacy.json`，uni-app flavor） | 对应预处理脚本生成 |

> Hook 检测到以上文件被直接编辑时，应提示「请改源头配置，不要手改生成文件」。

### 多项目 / 构建 / 发布配置

| 文件 | 风险点 |
|------|--------|
| `config/projects/*.ts` | 多项目配置（主题/API/能力） |
| `<路由配置源>` | 页面路由源头 |
| `<应用配置源>` | 应用清单源头 |
| `env/.env.production` | 生产环境 |
| `scripts/*` 构建与发布脚本 | 构建链路 |
| tabbar/导航配置（如 `src/tabbar/config.ts`，uni-app flavor） | 导航配置 |

## Hook 扫描规则

- `scripts/ai-hooks/stop-validate.mjs` 扫描 working tree，命中上述路径时输出 High Risk 提示。
- 提示内容引用 `.agents/rules/high-risk-rules.md` 的输出要求，不重复列字段。
- 第一阶段只 warning，不阻断。
