---
applicable_flavors: [<FRAMEWORK>, admin-naive]
---

# Component Skill

## 1. Skill 目标

本 Skill 用于规范 Vue3 + <FRAMEWORK> 组件开发，重点约束组件归属、Props / Emits / Slots、样式隔离、多端兼容和公共组件风险。

适用项目：Vue3 + TypeScript + <FRAMEWORK> + <UI_LIB> + <CSS_SOLUTION>。

## 2. 适用场景

- 新增全局公共组件。
- 新增模块公共组件。
- 新增页面私有组件。
- 拆分大型页面 template。
- 修改公共组件 API。
- Review 组件相关 diff。

### 不适用

- 页面级生命周期、路由、模块归属 → `<FRAMEWORK>-skill.md`
- 全局状态读写与持久化 → `pinia-skill.md`
- 请求层封装与接口类型 → `api-skill.md`
- 通用 Vue / TS 语法与类型安全 → `vue3-typescript-skill.md`

## 3. 组件归属

```text
全局公共组件：
src/components/

模块公共组件：
src/<MODULES>/<Package>/components/

页面私有组件：
src/pages/<page>/components/
src/<MODULES>/<Package>/pages/<page>/components/
```

规则：

1. 单页面使用的组件优先放页面私有目录。
2. 单模块复用的组件放模块 `components/`。
3. 跨模块稳定复用后再上升到 `src/components/`。
4. 不跨模块引用其他模块私有组件。
5. 新增全局组件命名优先 `Ui*` 或 `Biz*`，存量 `fg-*` 仅维护历史。

## 4. 编码规则

- 使用 `<script setup lang="ts">`。
- 使用 Composition API。
- Props 必须定义类型。
- Emits 必须定义类型。
- Slots 必须说明用途和作用域数据。
- 公共组件不直接请求接口。
- 公共组件不直接跳业务路由。
- 公共组件不直接读写全局 store，除非是明确的基础能力组件。
- 样式使用 `scoped` 或团队约定方式隔离。
- 优先使用 <FRAMEWORK> 基础组件和 <UI_LIB> 组件。
- 若组件会在小程序模板中直接使用，页面/父组件应直接 import `.vue` 文件，避免只从 barrel export 导入导致页面 `usingComponents` 漏注册。

## 5. Props 规范

```ts
interface Props {
  title: string
  loading?: boolean
  disabled?: boolean
}

const props = withDefaults(defineProps<Props>(), {
  loading: false,
  disabled: false,
})
```

要求：

- Boolean 类型必须有默认值。
- 复杂对象必须抽 interface。
- 数组必须指定元素类型。
- 不使用 `Object`、`Array`、`any` 作为模糊类型。
- 不在组件内部修改 props。
- Props 字段名优先对齐数据源类型（接口返回 / 父级传入对象），父组件不做无意义重命名后下传；字段映射红线见 `.agents/rules/project-rules.md`。

## 6. Emits 规范

```ts
const emit = defineEmits<{
  confirm: [id: string]
  cancel: []
}>()
```

要求：

- 事件名语义清晰。
- 事件参数最小化。
- 不通过 emit 传递过大的业务对象。
- 用户操作事件必须能被父级明确处理。

## 7. UI 状态

组件应按需要支持：

- loading。
- disabled。
- empty。
- error。
- selected / active。
- readonly。
- skeleton，可选。

列表项、卡片、弹窗、表单类组件必须考虑空值和字段缺失。

## 8. 多端注意事项

- 不在组件中直接使用 `window`、`document`、`localStorage`。
- 不在组件中直接使用未隔离的 `wx.*`、`plus.*`。
- `<image>` 不使用 SVG。
- 需要安全区时使用 `safe-area-inset-*` 或项目封装。
- 小程序和 App 原生组件层级风险需要说明。
- 小程序自定义组件应保留真实根节点，避免仅用 `<template>` / fragment 承载复杂 `v-for` + `v-if` 内容造成排查困难。
- 小程序不支持运行时动态组件范式；组件渲染器必须用静态 import + 静态 `v-if` 分支。
- 鸿蒙专项逻辑使用 `APP-HARMONY`。

## 9. 输出格式

```md
## Component Scope

## Ownership

## Props

## Emits

## Slots

## States

## Platform Risks

## Usage

## Tests / Validation

## Human Review Focus
```

## 10. Review Checklist

```text
[ ] 组件归属是否正确
[ ] 是否使用 <script setup lang="ts">
[ ] Props / Emits 是否完整类型化
[ ] 是否存在 any
[ ] 公共组件是否直接请求接口
[ ] 公共组件是否直接跳业务路由
[ ] 是否跨模块引用私有组件
[ ] 是否处理 loading / empty / error
[ ] 样式是否污染全局
[ ] 是否有多端 API 风险
[ ] 小程序页面 JSON 是否正确生成 `usingComponents`
[ ] 是否避免 `<component :is>` / 动态组件用于小程序
[ ] 是否需要人工 Review
```

## 11. 禁止事项

- 禁止把页面业务流程塞进公共组件。
- 禁止公共组件默认依赖某个页面 store。
- 禁止组件直接调用 `原生请求`。
- 禁止在组件中写生产地址、AppID、密钥。
- 禁止无说明修改公共组件行为。
- 禁止在小程序关键路径依赖无法静态分析的组件导入方式而不验证产物。

