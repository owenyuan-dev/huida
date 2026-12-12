---
applicable_flavors: [<FRAMEWORK>, admin-naive]
---

# Composables Skill

## 1. Skill 目标

本 Skill 用于规范组合式函数开发，确保页面复杂状态、请求编排、副作用清理和可复用业务逻辑从页面中抽离，并保持类型安全。

## 2. 适用场景

- 分页列表。
- 下拉刷新和上拉加载。
- 表单提交。
- 登录守卫。
- 上传。
- 支付流程。
- 分享流程。
- 倒计时。
- IM 登录协调。
- 邀请码 / 口令流程。
- 页面过大需要拆逻辑。

### 不适用

- <BUSINESS_DOMAINS> 持久化、reset、全局状态 → `pinia-skill.md`
- 请求层封装与拦截器 → `api-skill.md`
- 组件定义与 Props / Emits → `component-skill.md`
- 平台原生能力封装 → `nativebridge-skill.md`

## 3. 目录归属

```text
全局通用：
src/hooks/
src/hooks/common/

业务专题：
src/hooks/<Business>/

模块私有：
src/<MODULES>/<Package>/hooks/

页面私有：
src/pages/<page>/hooks/
```

规则：

1. `common/` 只放基础通用能力，不放强业务逻辑。
2. 单模块使用的 hook 不上升到全局。
3. 不跨模块引用其他模块私有 hook。
4. 业务流程复杂时优先放 `services/`，hook 负责连接页面状态。

## 4. 命名和结构

命名：

```text
useXxx.ts
```

标准返回：

```ts
export function useExample() {
  // state
  // computed
  // actions
  // lifecycle helpers
  // cleanup

  return {
    state,
    computedValue,
    load,
    reset,
    cleanup,
  }
}
```

要求：

- state、computed、actions 边界清晰。
- 异步函数必须处理 loading 和 error。
- 有定时器、事件监听、订阅时必须提供 cleanup。
- 页面生命周期由页面触发，hook 不应隐式假设所有页面都用同一生命周期。

## 5. 分页 Hook 规则

分页必须处理：

- pageNo / pageSize。
- list。
- loading。
- refreshing。
- finished / hasMore。
- error。
- reset。
- 防重复请求。
- 下拉刷新 stop。

本项目优先复用：

```text
src/hooks/useZPaging.ts
```

除非场景不适合 z-paging，否则不要重复造分页体系。

## 6. 副作用规则

必须清理：

- setTimeout / setInterval。
- event bus 监听。
- IM / WebSocket 订阅。
- 页面滚动、曝光监听。
- 请求取消句柄，可选。

清理位置：

- 页面 `onUnload` 中调用 hook 的 cleanup。
- 组件 `onUnmounted` 中调用 cleanup。

## 7. 类型规则

- 输入参数必须定义类型。
- 返回值可以显式定义 interface，复杂 hook 必须定义。
- 列表项、接口返回、表单状态必须有类型。
- 不使用 `any` 掩盖接口差异。
- 类型优先复用 `src/typings/` 或模块内类型。

## 8. 输出格式

```md
## Composable Scope

## State

## Computed

## Actions

## Side Effects

## Cleanup

## Usage Example

## Tests / Validation

## Platform Risks
```

## 9. Review Checklist

```text
[ ] 是否应该抽成 hook
[ ] hook 归属是否正确
[ ] 是否有明确输入和返回类型
[ ] 是否处理 loading / error
[ ] 是否防重复请求
[ ] 是否清理副作用
[ ] 是否跨模块引用
[ ] 是否误放业务 service 逻辑
[ ] 是否存在 any
```

## 10. 禁止事项

- 禁止 hook 隐式修改不相关全局 store。
- 禁止 hook 中散落平台专属 API。
- 禁止 hook 直接写页面跳转，除非职责就是导航或守卫。
- 禁止将复杂支付、认证、订单状态机全部塞进 hook，核心流程应进入 service。

