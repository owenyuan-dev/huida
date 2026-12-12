# kb-qa-chat（uni_modules 标准插件）

面向 **uni-app（微信小程序 / 抖音小程序 / 支付宝小程序 / H5 / iOS & Android App）** 的企业知识库智能客服插件，遵循 DCloud `uni_modules` 与 `easycom` 规范，**无需手动 import**，拖入项目即可直接使用。

---

## 1. 快速接入（30 秒完成）

1. 将本目录 `kb-qa-chat` 整个复制到宿主 uni-app 项目的 `uni_modules/` 目录下；
2. 在小程序后台（微信/抖音）将你的 RAG API 域名配置到 `request合法域名`；
3. 在任意页面直接使用 `<kb-qa-chat>`：

### 模式 A：右下角悬浮客服球（适合电商详情页 / 首页）

```vue
<template>
  <view>
    <!-- 业务页面内容 -->
    <kb-qa-chat
      mode="float"
      base-url="https://kb.yourcompany.com/rag-api"
      widget-key="your-widget-key"
      :kb-ids="[1]"
      :use-wechat-contact="true"
      extra-context="商品: 旗舰版智能硬件; 订单状态: 已发货"
      @handoff="onHandoff"
    />
  </view>
</template>

<script setup>
function onHandoff(payload) {
  console.log('触发转人工:', payload);
  // 抖音/App/H5 可在此跳转人工客服页或拉起 IM SDK
}
</script>
```

### 模式 B：独立客服页面内嵌（`mode="inline"`）

```vue
<template>
  <view style="height: 100vh;">
    <kb-qa-chat
      mode="inline"
      base-url="https://kb.yourcompany.com/rag-api"
      :bearer-token="userJwtToken"
      :kb-ids="[1, 2]"
      :enable-stream="true"
    />
  </view>
</template>
```

---

## 2. Props 与事件说明

| 属性 | 类型 | 默认值 | 说明 |
| :--- | :--- | :--- | :--- |
| `base-url` | `String` | 必填 | RAG 引擎或 Spring Boot 网关根地址 |
| `mode` | `'inline' \| 'float'` | `'inline'` | 内嵌页模式 / 悬浮球抽屉模式 |
| `kb-ids` | `Number[]` | `[1]` | 绑定的知识库 ID 列表 |
| `widget-key` | `String` | `''` | 对外访客态鉴权密钥（`X-Widget-Key`） |
| `bearer-token` | `String` | `''` | 员工/会员态 JWT（配合 Spring Boot 网关做 RBAC 权限收口） |
| `enable-stream` | `Boolean` | `false` | 是否启用 `enableChunked` 流式分块（不支持的端自动降级为同步请求） |
| `use-wechat-contact` | `Boolean` | `false` | 拒答转人工按钮是否直接绑定微信小程序 `open-type="contact"` |
| `extra-context` | `String` | `''` | 业务上下文透传（如当前浏览的商品/订单摘要） |

- **事件**：`@reply`（收到回答）、`@refused`（触发阈值拒答）、`@handoff`（用户点击转人工）、`@citation-click`（点击某条参考来源）。
- **组件方法（通过 `ref` 调用）**：`open()`、`close()`、`ask(question)`、`clearMessages()`。
