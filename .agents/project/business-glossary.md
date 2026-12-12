# Business Glossary

> 来源：`CLAUDE.md`、`docs/guide/README.md`、代码模块索引
> 最后校准：2026-06-30

## 直播

| 术语 | 含义 | 相关位置 |
| --- | --- | --- |
| 直播间 | 用户观看直播、互动、购买商品的核心页面 | `src/<MODULES>/<BUSINESS_DOMAINS>/` |
| <THIRD_PARTY_LIVE_SDK> Lite | 直播核心能力集成模板 | `src/<MODULES>/<BUSINESS_DOMAINS>/` |
| 直播广场 | 直播列表和推荐入口 | `src/<MODULES>/<BUSINESS_DOMAINS>/`（原 LiveBroadcast 已并入） |
| 直播数据 | 主播或运营侧数据查看 | `src/<MODULES>/<BUSINESS_DOMAINS>/`、`src/<MODULES>/<BUSINESS_DOMAINS>/` |
| 埋点（原 CLS） | 直播、曝光、行为日志上报 | `src/services/track/`（接口 `/api/dw/eventBatch`） |

## 电商

| 术语 | 含义 | 相关位置 |
| --- | --- | --- |
| 商品 | 商品详情、列表、购买入口 | `src/<MODULES>/<BUSINESS_DOMAINS>/` |
| 订单 | 用户订单、支付、售后链路 | `src/<MODULES>/<BUSINESS_DOMAINS>/`、`<BUSINESS_DOMAINS>` |
| 售后 | 退款、退货等交易后链路 | `<BUSINESS_DOMAINS>` |
| 地址 | 收货地址、门店自提地址等 | `<BUSINESS_DOMAINS>`、`<BUSINESS_DOMAINS>` 存量 |

## 门店与核销

| 术语 | 含义 | 相关位置 |
| --- | --- | --- |
| 门店 | 门店后台、门店商品、门店报表等能力 | `src/<MODULES>/<BUSINESS_DOMAINS>/`（2026-07-05 从 <BUSINESS_DOMAINS> 拆分） |
| 核销 | 优惠券、订单或自提的核销动作 | `src/<MODULES>/<BUSINESS_DOMAINS>/` |
| 店员/员工 | 门店人员管理 | `src/<MODULES>/<BUSINESS_DOMAINS>/` |

## 账户与钱包

| 术语 | 含义 | 相关位置 |
| --- | --- | --- |
| 钱包 | 余额、虚拟账户、资金配置 | `src/api/money.ts`、`src/store/walletConfig.ts` |
| 账户 | 用户信息、认证、资产 | `<BUSINESS_DOMAINS>`、`src/store/user.ts` |
| 权限 | 登录态、路由拦截、业务可见性 | `src/router/interceptor.ts`、`src/services/authService.ts` |

## 营销与优惠券

| 术语 | 含义 | 相关位置 |
| --- | --- | --- |
| 优惠券 | 领取、核销、口令码、营销券 | `src/hooks/CouponRedemption/`、`src/store/couponInviteCode.ts` |
| 邀请码 | 用户、组织、门店、渠道邀请参数 | `src/hooks/useInviteCodeFlow.ts`、`src/store/invite.ts` |
| 口令 | 剪贴板或 scheme 中的跳转参数 | `src/services/shareService.ts`、`src/hooks/useAppParams.ts` |
| 营销管理 | 发券、活动、直播营销后台能力 | `src/<MODULES>/<BUSINESS_DOMAINS>/` |

## IM 与消息

| 术语 | 含义 | 相关位置 |
| --- | --- | --- |
| TIM | 腾讯云 IM SDK | `src/services/imService.ts` |
| <THIRD_PARTY_IM_SDK> | 腾讯云 IM UI 组件 | `src/<MODULES>/<BUSINESS_DOMAINS>/<THIRD_PARTY_IM_SDK>/`（2026-07-05 由主包迁入 <BUSINESS_DOMAINS> 模块） |
| IM 健康管理 | 登录重试、状态恢复、等待就绪 | `src/services/imHealthManager.ts` |
| 消息列表 | 未读、会话、通知 | `src/store/messageList.ts` |

## 高风险业务词

遇到以下词汇时，AI 任务应默认提高风险等级：

- 登录、认证、权限、token。
- 支付、订单、退款、钱包、余额、优惠券。
- 核销、门店后台、员工、财务。
- 上传、定位、推送、App 更新。
- manifest、pages、项目配置、发布。

