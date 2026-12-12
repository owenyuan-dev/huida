---
applicable_flavors: [<FRAMEWORK>, admin-naive]
---

# Pinia Skill

## 1. Skill 目标

本 Skill 用于规范 Pinia store 的设计、类型、持久化、重置和 Review，避免把页面状态滥用为全局状态。

## 2. 适用场景

- 新增 store。
- 修改登录态、用户信息、钱包、订单、IM、配置类 store。
- 跨页面状态共享。
- store 持久化。
- 登录退出后的状态重置。
- Review store diff。

### 不适用

- 请求与接口类型 → `api-skill.md`
- 组件 Props / Emits / Slots → `component-skill.md`
- hooks 副作用编排与分页 → `composables-skill.md`
- 多项目配置与租户隔离机制 → `saas-config-skill.md`

## 3. 本项目约定

项目 store 位于：

```text
src/store/
```

入口和持久化相关关键文件：

```text
src/store/index.ts
src/store/<STORE_LAYER>.ts
src/enum/stores.ts
```

规则：

1. 跨页面共享状态才进入 store。
2. 单页面 UI 状态不进入全局 store。
3. <BUSINESS_DOMAINS> 负责状态和 action，不写页面 UI 细节。
4. 复杂业务流程优先进入 `services/`，store 保存必要状态。
5. 持久化必须考虑多项目 / 租户隔离。
6. 登录退出必须清理敏感 store。

## 4. <BUSINESS_DOMAINS> 设计

推荐 Setup <BUSINESS_DOMAINS>：

```ts
export const useExampleStore = defineStore('example', () => {
  const list = ref<ExampleItem[]>([])
  const loading = ref(false)

  function reset() {
    list.value = []
    loading.value = false
  }

  return {
    list,
    loading,
    reset,
  }
})
```

要求：

- state 必须有类型。
- action 名称语义清晰。
- getter / computed 不产生副作用。
- reset 函数用于退出登录或切换租户。
- 不把接口错误原样暴露给 UI。

## 5. 持久化规则

需要持久化的状态：

- token。
- 用户信息。
- 项目 / 租户配置。
- 必要的全局设置。

不建议持久化：

- 页面列表数据。
- 临时筛选条件，除非有明确体验要求。
- loading / error 状态。
- 支付中间态。
- 未脱敏隐私数据。

持久化前必须确认：

- key 是否集中管理。
- 是否按项目 / 租户隔离。
- 退出登录是否清理。
- 是否有敏感信息风险。

## 6. 高风险 <BUSINESS_DOMAINS>

以下 store 相关变更必须人工 Review：

- token / user / auth。
- wallet / money。
- order。
- appUpdate。
- IM 用户凭证。
- commonStoreSetting。
- 全局配置和权限状态。

## 7. 输出格式

```md
## <BUSINESS_DOMAINS> Scope

## State

## Actions

## Persistence

## Reset Strategy

## Integration Points

## Risk Level

## Tests / Validation
```

## 8. Review Checklist

```text
[ ] 是否真的需要全局 store
[ ] state 是否有明确类型
[ ] 是否存在 any
[ ] 是否滥用持久化
[ ] 是否处理退出登录 reset
[ ] 是否按项目 / 租户隔离
[ ] 是否把 UI 临时状态放进 store
[ ] 是否在 store 中写复杂页面逻辑
[ ] 是否影响登录、钱包、订单等高风险链路
```

## 9. 禁止事项

- 禁止把单页面弹窗、loading、tab 状态放入全局 store。
- 禁止 store 直接依赖页面组件。
- 禁止持久化敏感信息而不说明风险。
- 禁止修改高风险 store 不写影响范围和回归建议。

