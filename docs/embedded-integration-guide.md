# 全端嵌入式插件与全渠道客服对接指南（PC 原生 JS · uni-app · 企微 · 抖音 · 电商客服）

> 基于“**一套 RAG 核心引擎 + 统一客服编排器（转人工护栏 / 话术清洗）+ 多端轻量化接入层**”架构，支持将企业知识库问答能力快速嵌入客户现有的 **官网、老旧 ERP/CRM、uni-app 小程序/App、企业微信、抖音与各大电商客服工作台**。

---

## 一、全端与全渠道能力总览

| 业务渠道 | 推荐接入形态 | 仓库产物 / 接口路径 | 核心特性 |
| :--- | :--- | :--- | :--- |
| **PC 官网 / 老旧业务系统（jQuery/PHP/JSP/Vue/React）** | **无框架原生 JS 插件**（Shadow DOM 隔离，零依赖） | [kb-qa-widget.js](file:///home/yosan/projects/kb-qa-rag/web/public/widget/kb-qa-widget.js)<br>[demo.html](file:///home/yosan/projects/kb-qa-rag/web/public/widget/demo.html) | 支持 `float` 悬浮球 + `inline` 容器内嵌双模式、`window.KbQaWidget.mount()` 动态挂载、SSE 流式与同步降级、拒答自动转人工回调 |
| **微信 / 抖音 / 支付宝小程序 · App · H5** | **标准 `uni_modules` 插件包**（`easycom` 免引入） | [packages/uni_modules/kb-qa-chat/](file:///home/yosan/projects/kb-qa-rag/packages/uni_modules/kb-qa-chat/readme.md)<br>[@kb-qa-rag/sdk](file:///home/yosan/projects/kb-qa-rag/packages/sdk/src/index.ts) | 拖入 `uni_modules/` 即用；支持 `float`/`inline`、`enableChunked` 流式自动降级、微信小程序 `open-type="contact"` 原生转人工 |
| **企业微信（内部员工助手 / 外部微信客服 KF）** | **官方加密回调 + `sync_msg` 拉取 + 原生转人工** | [wecom.py](file:///home/yosan/projects/kb-qa-rag/src/kb_qa/channels/wecom.py)<br>`GET/POST /api/v1/channels/wecom/callback` | 完整实现 SHA1 + AES-256-CBC 加解密、5 秒回执 `success`、微信客服游标拉取 `sync_msg` 与拒答自动调用 `kf/service_state/trans` 转人工坐席 |
| **微信小程序客服 / 微信公众号客服** | **微信消息推送回调（JSON/XML 双兼容）** | [wechat_mp.py](file:///home/yosan/projects/kb-qa-rag/src/kb_qa/channels/wechat_mp.py)<br>`GET/POST /api/v1/channels/wechat-mp/callback` | 支持 SHA1 验签、主动 `message/custom/send` 回复，拒答/客诉时自动返回官方 `transfer_customer_service` XML 无缝转接微信人工客服 |
| **抖音（企业号私信 / 抖音小程序客服）** | **抖音开放平台 Webhook + 私信主动回复** | [douyin.py](file:///home/yosan/projects/kb-qa-rag/src/kb_qa/channels/douyin.py)<br>`POST /api/v1/channels/douyin/webhook` | 支持 `X-Douyin-Signature` SHA1 验签、`verify_webhook` challenge 握手、幂等去重与 IM 纯文本清洗 |
| **抖店飞鸽开放平台** | **抖店消息推送 Webhook（批量消息 + 探活）** | [douyin.py](file:///home/yosan/projects/kb-qa-rag/src/kb_qa/channels/douyin.py)<br>`POST /api/v1/channels/doudian/webhook` | 支持 `event-sign` MD5 验签、自动处理 `tag="0"` 探活、解析商品/订单摘要辅助 RAG 问答 |
| **电商客服（淘宝千牛 / 京东咚咚 / 拼多多 / 有赞 / Shopify）** | **全自动 Webhook + 坐席 Copilot 辅助双模式** | [ecommerce.py](file:///home/yosan/projects/kb-qa-rag/src/kb_qa/channels/ecommerce.py)<br>`POST /api/v1/channels/ecommerce/webhook`<br>`POST /api/v1/channels/ecommerce/copilot` | 支持传入 `order_context`（商品/SKU/订单/物流），自动识别客诉/退货纠纷或知识库拒答返回 `handoff_to_human`；Copilot 模式嵌在坐席右侧零封号风险 |
| **飞书 / 钉钉企业客服机器人** | **事件订阅 / Outgoing Webhook** | [im_platforms.py](file:///home/yosan/projects/kb-qa-rag/src/kb_qa/channels/im_platforms.py)<br>`POST /api/v1/channels/feishu/webhook`<br>`POST /api/v1/channels/dingtalk/webhook` | 飞书 `url_verification` 握手 + `@机器人` 清洗 + 异步回复；钉钉 HMAC-SHA256 验签 + Markdown 卡片直出 |

---

## 二、PC 无框架原生 JS 嵌入（供第三方客户系统使用）

### 1. 右下角悬浮客服球（一行 `<script>` 接入）

```html
<script
  src="https://kb.yourcompany.com/widget/kb-qa-widget.js"
  data-api-base="https://kb.yourcompany.com/rag-api/api/v1"
  data-mode="float"
  data-kb-ids="1"
  data-title="企业知识库智能客服"
  data-widget-key="your-public-widget-key"
  data-handoff-text="转人工客服"
  data-handoff-url="https://work.weixin.qq.com/kfid/your-kf-id"
  data-theme="#2080f0"
></script>
```

### 2. 嵌入管理后台 / 客服工作台指定容器（`inline` 模式）

```html
<div id="agent-kb-sidebar" style="width: 380px; height: 640px;"></div>
<script src="https://kb.yourcompany.com/widget/kb-qa-widget.js" data-auto-mount="false"></script>
<script>
  const sidebar = window.KbQaWidget.mount('#agent-kb-sidebar', {
    mode: 'inline',
    apiBase: 'https://kb.yourcompany.com/rag-api/api/v1',
    bearerToken: window.__USER_JWT__, // 走 Spring Boot 网关做 RBAC 部门知识库权限隔离
    title: '坐席知识库助手',
    extraContext: '当前工单: 售后退换货',
  });
  // 监听拒答或点踩触发的转人工事件，对接客户现有工单系统
  sidebar.on('handoff', ({ question, reason, userId }) => {
    console.log('创建人工工单:', { question, reason, userId });
  });
</script>
```

> 本地实时演示页（含悬浮球 + Inline 双模式同屏体验）：`http://127.0.0.1:8088/widget/demo.html`

---

## 三、uni-app 标准插件（`uni_modules/kb-qa-chat`）

将 [packages/uni_modules/kb-qa-chat/](file:///home/yosan/projects/kb-qa-rag/packages/uni_modules/kb-qa-chat/readme.md) 整体拷贝到宿主 uni-app 项目的 `uni_modules/` 目录，无需 `import` 即可在微信/抖音/支付宝小程序、H5 与 App 中直接使用：

```vue
<template>
  <kb-qa-chat
    mode="float"
    base-url="https://kb.yourcompany.com/rag-api"
    widget-key="your-public-widget-key"
    :kb-ids="[1]"
    :use-wechat-contact="true"
    extra-context="商品: 旗舰版降噪耳机"
    @handoff="handleHandoff"
  />
</template>
```

---

## 四、企业微信 / 抖音 / 电商客服对接实战

### 1. 企业微信（自建应用 & 微信客服）

1. 在 `.env` 中填入：`WECOM_CORP_ID`、`WECOM_AGENT_ID`、`WECOM_SECRET`、`WECOM_TOKEN`、`WECOM_ENCODING_AES_KEY`、`WECOM_DEFAULT_KB_IDS=1`；
2. 在企业微信管理后台 →「应用管理 → 接收消息 → 设置 API 接收」填入：
   - **URL**：`https://kb.yourcompany.com/rag-api/api/v1/channels/wecom/callback`
   - **Token / EncodingAESKey**：与 `.env` 保持一致；
3. 点击保存时，后端 `GET /api/v1/channels/wecom/callback` 自动完成 SHA1 验签与 AES-256-CBC `echostr` 解密握手；收到员工/客户消息时 `POST` 接口在 5 秒内回执 `success`，并在后台异步执行 RAG 检索问答后调用企微 API 推送结果。

### 2. 抖音（企业号私信 & 抖音小程序客服）

1. 在 `.env` 中填入：`DOUYIN_CLIENT_KEY`、`DOUYIN_CLIENT_SECRET`、`DOUYIN_ACCESS_TOKEN`、`DOUYIN_DEFAULT_KB_IDS=1`；
2. 在抖音开放平台 Webhook 配置地址：`https://kb.yourcompany.com/rag-api/api/v1/channels/douyin/webhook`；
3. 后端自动处理 `verify_webhook` 的 `challenge` 握手校验与 `X-Douyin-Signature` 验签，收到私信/客服消息后自动清洗 Markdown（避免抖音私信显示 `**` 符号）并回复；若命中“投诉/转人工”或知识库拒答，返回 `action: "handoff_to_human"`。

### 3. 电商客服对接（抖店飞鸽 / 淘宝千牛 / 京东咚咚 / 拼多多 / Shopify）

电商场景强风控，**强烈建议区分两条落地路线**：

- **路线 A（推荐合规首选）：坐席 Copilot 辅助模式**（`POST /api/v1/channels/ecommerce/copilot`）
  - 通过官方客服工作台插件（如千牛/飞鸽侧边栏）或我们的 PC `inline` JS 插件嵌入坐席右侧；
  - 传入 `buyer_message` + `order_context`（商品/SKU/订单状态/物流），RAG 实时生成**口语化推荐回复话术** + **内部政策依据页码** + **高风险人工复核提醒**，由坐席审核一键发送，**零自动化封号风险**。
- **路线 B：官方 ISV / 开放平台全自动机器人 Webhook**（`POST /api/v1/channels/ecommerce/webhook`）
  - 适合通过各平台官方认证的客服机器人接口或自建独立站（Shopify / 有赞 / 自研商城）接入；
  - 支持 `X-Webhook-Signature`（HMAC-SHA256）防伪造验签；
  - 请求示例：

```bash
curl -X POST http://127.0.0.1:8088/rag-api/api/v1/channels/ecommerce/webhook \
  -H "Content-Type: application/json" \
  -d '{
    "platform": "douyin_shop",
    "shop_id": "shop_001",
    "buyer_id": "buyer_9527",
    "message": "刚签收两天不想要了可以退货吗？",
    "order_context": {
      "product_name": "旗舰降噪耳机 Pro",
      "order_status": "已签收"
    }
  }'
```

---

## 五、统一智能转人工护栏与生产安全清单

1. **三层转人工兜底**（见 [base.py](file:///home/yosan/projects/kb-qa-rag/src/kb_qa/channels/base.py)）：
   - **显式/高风险词零延迟拦截**：命中“转人工 / 人工客服 / 投诉 / 维权 / 12315 / 差评 / 退款纠纷”等关键词，直接跳过大模型调用返回 `need_handoff=True`；
   - **置信度阈值拒答转人工**：当 `qwen3-rerank` 最高分 `< 0.58` 触发拒答时，自动标记 `need_handoff=True`，杜绝电商售后场景乱承诺退款/赔偿；
   - **用户点踩转人工**：PC 与 uni-app 插件均支持用户手动点击转人工按钮，抛出标准事件交由宿主系统拉起人工会话或创建工单。
2. **公网与租户隔离**：
   - 公网客服（官网/抖音/电商）仅绑定 `public` 公开产品与售后知识库；内部员工助手（企微/管理后台）经 Phase 2 [Spring Boot 网关](file:///home/yosan/projects/kb-qa-rag/gateway-java) 强制校验 JWT 与部门 `kb_ids` 交集；
   - 生产环境务必在 `.env` 配置 `WIDGET_API_KEY`、`ECOMMERCE_WEBHOOK_SECRET`、`CORS_ORIGINS` 白名单及网关限流。
