# `.agents/templates/component-template.md`

> Vue3 + <FRAMEWORK> 组件模板。配套 `.agents/skills/core/component-skill.md`、`.agents/workflows/development.md`、`.agents/project/ui-standard.md`。
> **技术栈对齐**：`<script setup lang="ts">`；通用 UI 优先 <UI_LIB>（导航栏必须 `<NAVBAR>`）；样式优先 <CSS_SOLUTION> 原子类；跨端 API 平台分支隔离。
> 复制到目标组件目录后替换 `<...>` 占位符。

## 组件归属（先定层级）

```text
src/components/Ui*/index.vue         全局通用 UI 组件（Ui 前缀，无业务）
src/components/Biz*/index.vue        全局业务组件（Biz 前缀，可含轻业务）
src/<MODULES>/<Pkg>/components/    模块公共组件（仅模块内复用）
<page>/components/                    页面私有组件（仅本页使用）
```

> **规则**：公共组件（`src/components/`）不直接请求接口、不直接跳业务路由；需要时通过 Props/Emits 上抛。不跨模块引用其他模块私有组件。

## 组件模板

```vue
<template>
  <view class="base-component">
    <!-- Loading 状态 -->
    <view v-if="loading" class="base-component__loading">
      <slot name="loading">
        <text>加载中...</text>
      </slot>
    </view>

    <!-- Empty 状态 -->
    <view v-else-if="empty" class="base-component__empty">
      <slot name="empty">
        <text>暂无数据</text>
      </slot>
    </view>

    <!-- 默认内容 -->
    <view v-else class="base-component__content">
      <slot>
        <text>{{ title }}</text>
      </slot>
    </view>
  </view>
</template>

<script setup lang="ts">
import { computed } from 'vue';

/**
 * 组件说明：
 * - 组件名称：<Ui/Biz/页面私有 前缀><Name>
 * - 组件用途：<解决什么问题>
 * - 归属：全局 src/components/ / 模块 / 页面私有
 * - 是否业务组件：是 / 否
 * - 是否可复用：是 / 否
 * - 是否依赖页面状态：是 / 否（公共组件应为否）
 */

interface Props {
  /** 标题 */
  title?: string;
  /** 是否加载中 */
  loading?: boolean;
  /** 是否为空状态 */
  empty?: boolean;
  /** 是否禁用 */
  disabled?: boolean;
}

const props = withDefaults(defineProps<Props>(), {
  title: '',
  loading: false,
  empty: false,
  disabled: false,
});

const emit = defineEmits<{
  click: [];
  confirm: [value: string];
  cancel: [];
}>();

const isClickable = computed(() => !props.disabled && !props.loading);

function handleClick() {
  if (!isClickable.value) return;
  emit('click');
}

function handleConfirm(value: string) {
  emit('confirm', value);
}

function handleCancel() {
  emit('cancel');
}

// 仅明确需要被父组件调用时才 defineExpose
defineExpose({ handleConfirm, handleCancel });
</script>

<style scoped lang="scss">
/* 优先使用 <CSS_SOLUTION> 原子类；确需 scoped 样式时写在这里 */
.base-component {
  width: 100%;
  box-sizing: border-box;

  &__loading,
  &__empty {
    min-height: 120rpx;
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 26rpx;
    color: var(--color-text-tertiary);
  }

  &__content {
    width: 100%;
  }
}
</style>
```

## 何时优先用 <UI_LIB>

> **核心原则：优先使用 <UI_LIB> 组件库。导航栏必须 `<NAVBAR>`，禁止自定义第三方导航栏。**

| 场景 | 要求 | 组件 |
|------|------|------|
| 导航栏 | **必须**用 <UI_LIB> | `<<NAVBAR> />` |
| 按钮/表单/列表/弹窗等通用 UI | 优先 <UI_LIB>，不满足再自研 | 参考 <UI_LIB> 文档 |
| 图标 | 优先 <UI_LIB> 内置 | `<up-icon />` |
| 特殊业务组件 | <UI_LIB> 无法满足时，封装到 `src/components/` | 需团队评审 |

## AI 生成组件时必须补充

```md
## 组件用途
## Ownership（全局 Ui*/Biz* / 模块 / 页面私有）
## Props（类型、默认值、用途）
## Emits（触发时机、参数）
## Slots（默认 + 具名）
## States（loading / empty / disabled / error）
## Usage（页面调用示例）
## Platform Risks（H5 / mp-weixin / App / 鸿蒙）
## Tests / Validation
## Human Review Focus（公共组件变更必填）
```

## 设计原则

```text
1. 组件单一职责。
2. 公共组件（src/components/）不直接请求接口、不直接跳业务路由。
3. 业务组件尽量不直接依赖页面状态。
4. 不修改 props（单向数据流）。
5. 不默认操作全局 <BUSINESS_DOMAINS>。
6. 复杂逻辑抽 src/hooks。
7. Props / Emits 必须有 TypeScript 类型。
8. 必须考虑 loading / empty / disabled 等状态。
9. 跨端 API（window/document/localStorage/wx.*/plus.*）平台分支隔离。
```

## 禁止事项

```text
1. 禁止组件直接调用 原生请求；走 src/api。
2. 禁止公共组件内部写死页面路径 / 直接跳业务路由。
3. 禁止组件承担过多页面业务。
4. 禁止无类型 Props / Emits。
5. 禁止使用 any 作为默认类型。
6. 禁止随意使用 !important。
7. 禁止导航栏不用 <NAVBAR> 自定义第三方导航栏。
8. 禁止跨模块引用其他模块私有组件。
9. 禁止硬编码颜色（`#fff`/`#333`/`#666`/`#999`/`#f8f8f8`），用 `$ui-*` 别名或 `var(--color-*)`。
```
