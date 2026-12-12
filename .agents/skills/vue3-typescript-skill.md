---
applicable_flavors: [<FRAMEWORK>, admin-naive]
---

# Vue3 + TypeScript Skill

## 1. Skill 目标

本 Skill 是 Vue3 + TypeScript 的基础能力规范，用于约束 AI 在本项目中生成、修改、重构 Vue / TypeScript 代码时的基础语法、类型安全、响应式设计和可维护性。

本 Skill 只定义通用基础规则。更细的规则由专项 Skill 承担：

| 场景 | 使用 Skill |
| --- | --- |
| <FRAMEWORK> 页面、生命周期、导航、多端 | `.agents/skills/core/<FRAMEWORK>-skill.md` |
| 组件归属、Props / Emits / Slots、公共组件风险 | `.agents/skills/core/component-skill.md` |
| 组合式函数、分页、清理副作用 | `.agents/skills/core/composables-skill.md` |
| API、接口类型、请求层、错误码 | `.agents/skills/core/api-skill.md` |
| Pinia store、持久化、reset | `.agents/skills/core/pinia-skill.md` |
| UI、<UI_LIB>、<CSS_SOLUTION>、安全区 | `.agents/skills/ui-style-skill.md` |
| 测试计划和回归 | `.agents/skills/core/testing-skill.md` |
| Code Review | `.agents/skills/core/review-skill.md` |

## 2. 适用场景

- 修改 `.vue`、`.ts` 文件。
- 新增页面、组件、hook、store、service 的基础代码。
- 修复 TypeScript 类型问题。
- 重构响应式状态、computed、watch。
- Review Vue3 / TypeScript 基础规范。

### 不适用

- <FRAMEWORK> 页面生命周期、模块归属、多端平台分支 → `<FRAMEWORK>-skill.md`
- 请求层封装、接口类型、错误码 → `api-skill.md`
- 组件归属、Props / Emits / Slots 约束 → `component-skill.md`
- 样式与主题 token → `ui-style-skill.md`

## 3. 基础规则

AI 必须遵守：

1. 使用 Vue3 Composition API。
2. Vue SFC 使用 `<script setup lang="ts">`。
3. 新代码禁止使用 Options API。
4. 禁止无意义 `any` 和 `as any`。
5. Props、Emits、API 参数、API 响应、<BUSINESS_DOMAINS> state、表单状态必须有类型。
6. 复杂对象、列表项、接口数据必须抽明确 interface / type。
7. 派生状态使用 `computed`，不要在 `computed` 中产生副作用。
8. `watch` 只用于响应变化后的副作用，不滥用 deep watch。
9. 定时器、事件监听、订阅必须清理。
10. 代码必须可读、可 Review、可测试。

## 4. Vue SFC 基础结构

推荐结构：

```vue
<template>
  <view class="example-page">
    <!-- content -->
  </view>
</template>

<script setup lang="ts">
// imports

// types

// props / emits

// state

// computed

// watchers

// lifecycle

// methods
</script>

<style scoped lang="scss">
.example-page {
  // styles
}
</style>
```

规则：

- `<template>`、`<script setup lang="ts">`、`<style scoped>` 顺序保持稳定。
- import 放顶部，类型使用 `import type`。
- 业务方法按页面/组件阅读顺序组织，不把无关函数混在一起。
- 样式细节遵守 `.agents/skills/ui-style-skill.md`。

## 5. TypeScript 类型规范

### 5.1 类型位置

本项目类型位置：

```text
src/typings/    手写业务类型
src/types/      自动生成类型，不手改
模块内 types.ts 局部类型
```

规则：

1. 手写业务类型优先放 `src/typings/` 或模块内 `types.ts`。
2. `src/types/` 为自动生成类型，优先通过 `pnpm openapi` 更新。
3. 页面临时类型只服务当前文件时可写在文件内。
4. 跨模块复用类型必须抽出，避免重复定义。

### 5.2 interface / type 使用

推荐：

- 对象结构使用 `interface`。
- 联合类型、字面量类型、工具类型组合使用 `type`。
- API 响应、表单状态、列表项必须明确字段是否可选或可空。

示例：

```ts
interface ProductItem {
  id: string
  name: string
  coverUrl?: string
  price: number
}

type LoadStatus = 'idle' | 'loading' | 'success' | 'error'
```

## 6. 响应式状态

### 6.1 ref

简单值和数组优先使用 `ref`：

```ts
const loading = ref(false)
const keyword = ref('')
const list = ref<ProductItem[]>([])
```

规则：

- 数组必须指定元素类型。
- 不使用 `ref<any>()`。
- 不把不可控复杂实例放进响应式对象。

### 6.2 reactive

表单或稳定对象可使用 `reactive`：

```ts
interface FormState {
  username: string
  phone: string
}

const form = reactive<FormState>({
  username: '',
  phone: '',
})
```

规则：

- `reactive` 适合字段稳定的对象。
- 不把接口原始大对象无筛选地塞进 `reactive`。
- 需要整体替换的数据优先用 `ref`。

## 7. computed 规范

```ts
const hasData = computed(() => list.value.length > 0)
```

规则：

1. `computed` 只做派生状态。
2. 不在 `computed` 中请求接口。
3. 不在 `computed` 中修改 state。
4. 复杂 computed 拆成多个小 computed。
5. 大列表或重计算需要关注性能。

## 8. watch 规范

```ts
watch(
  () => keyword.value,
  (value) => {
    // side effect
  },
)
```

规则：

1. `watch` 只用于明确副作用。
2. 不滥用 `deep: true`。
3. watch 中请求接口必须防抖或防重复请求。
4. 监听页面参数、登录态、store 时必须说明原因。
5. 监听副作用需要在页面卸载或组件卸载时可停止。

## 9. 异步和错误处理

异步逻辑必须处理：

- loading。
- error。
- 空数据。
- 用户取消。
- 登录失效或权限不足，高风险时交给 API / service / guard 层处理。

示例：

```ts
const loading = ref(false)
const errorMessage = ref('')

async function loadData() {
  if (loading.value) return

  loading.value = true
  errorMessage.value = ''

  try {
    // call api / service
  } catch (error) {
    errorMessage.value = '加载失败，请稍后重试'
  } finally {
    loading.value = false
  }
}
```

规则：

- 页面不重复处理全局错误码。
- API 规则遵守 `.agents/skills/core/api-skill.md`。
- 用户可见错误提示必须可理解。
- 不把后端原始错误直接展示给用户。

## 10. 副作用清理

必须清理：

- `setTimeout`。
- `setInterval`。
- event bus 监听。
- IM / WebSocket 订阅。
- 页面滚动、曝光、resize 监听。

清理位置：

- <FRAMEWORK> 页面使用 `onUnload`。
- Vue 组件使用 `onUnmounted`。
- hook 需要暴露 `cleanup` 时遵守 `.agents/skills/core/composables-skill.md`。

## 11. 代码组织

推荐顺序：

```text
imports
types
props / emits
state
computed
watch
lifecycle
methods
```

拆分判断：

- 页面 template 过大，参考 `.agents/skills/core/component-skill.md`。
- 页面逻辑过重，参考 `.agents/skills/core/composables-skill.md`。
- 跨页面状态，参考 `.agents/skills/core/pinia-skill.md`。
- 接口和错误处理，参考 `.agents/skills/core/api-skill.md`。

## 12. AI 输出格式

当任务主要涉及 Vue3 + TypeScript 基础代码时，输出：

```md
## Implementation Notes

## Type Design

## Reactivity Design

## Side Effects / Cleanup

## Related Skills

## Risks

## Tests / Validation
```

## 13. Review Checklist

```text
[ ] 是否使用 <script setup lang="ts">
[ ] 是否使用 Composition API
[ ] 是否存在 Options API 新代码
[ ] 是否存在 any / as any
[ ] 类型是否放在正确位置
[ ] ref / reactive 是否合理
[ ] computed 是否无副作用
[ ] watch 是否必要且可控
[ ] 异步逻辑是否处理 loading / error
[ ] 定时器和监听是否清理
[ ] 是否应该转交 component / composables / pinia / api skill
```

## 14. 禁止事项

- 禁止使用 Options API 写新代码。
- 禁止用 `any`、`as any`、`as unknown as` 绕过类型设计。
- 禁止在 `computed` 中发请求或修改 state。
- 禁止无理由 deep watch。
- 禁止不清理定时器、监听、订阅。
- 禁止把页面业务、组件规则、API 规则、<BUSINESS_DOMAINS> 规则全部塞进本 Skill，遇到专项场景必须引用对应 Skill。

