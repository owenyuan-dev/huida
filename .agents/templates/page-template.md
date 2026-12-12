# `.agents/templates/page-template.md`

> <FRAMEWORK> 页面模板。配套 `.agents/skills/core/<FRAMEWORK>-skill.md`、`.agents/workflows/development.md`。
> **技术栈对齐**：主包 `src/pages/`、模块 `src/<MODULES>/<Package>/pages/`；路由由 `<路由配置源>` 生成 `src/<路由配置>`（禁手改）；导航栏优先 <UI_LIB> `<NAVBAR>`；请求走 <HTTP_LIB> + `src/api`；状态走 `src/hooks` / `src/store`。
> 复制到目标页面目录后替换 `<...>` 占位符，并按需保留分页/刷新逻辑。

## 页面模板

```vue
<route lang="json">
{
  "style": { "navigationBarTitleText": "页面标题" }
}
</route>

<template>
  <view class="page-template">
    <!-- 导航栏：优先 <UI_LIB> <NAVBAR> -->
    <<NAVBAR> title="页面标题" :placeholder="true" @leftClick="onBack" />

    <!-- Loading 状态 -->
    <view v-if="loading" class="page-template__loading">
      <text>加载中...</text>
    </view>

    <!-- Error 状态 -->
    <view v-else-if="error" class="page-template__error">
      <text>{{ error }}</text>
      <button class="page-template__retry" @click="handleRetry">重新加载</button>
    </view>

    <!-- Empty 状态 -->
    <view v-else-if="isEmpty" class="page-template__empty">
      <text>暂无数据</text>
    </view>

    <!-- Content 内容区 -->
    <view v-else class="page-template__content">
      <!-- 页面内容写在这里 -->
    </view>
  </view>
</template>

<script setup lang="ts">
import { 页面生命周期, onPullDownRefresh, onReachBottom, 页面生命周期, onUnload } from '@dcloudio/<FRAMEWORK>';
import { computed, ref } from 'vue';
// import { getXxxDetail } from '@/api/<module>';
// import type { XxxDetailVO } from '@/typings/<module>';

/**
 * 页面说明：
 * - 页面名称：<名称>
 * - 页面路径：<主包 src/pages/xxx 或 模块 src/<MODULES>/<Pkg>/pages/xxx>
 * - 页面职责：<职责>
 * - 是否需要登录：是 / 否（路由拦截器配置）
 * - 是否需要分页：是 / 否
 * - 是否需要下拉刷新：是 / 否（<路由配置源> 的 enablePullDownRefresh）
 * - 是否涉及平台差异：H5 / mp-weixin / App / 鸿蒙
 */

interface PageOptions {
  id?: string;
}

interface PageData {
  id: string;
  title: string;
}

// ─── State ───
const loading = ref(false);
const error = ref('');
const detail = ref<PageData | null>(null);

// 分页状态（长列表优先复用 src/hooks/useZPaging，此处仅示例）
const list = ref<PageData[]>([]);

const isEmpty = computed(() => !loading.value && !error.value && !detail.value && list.value.length === 0);

/** 页面加载：读取参数、初始化 */
页面生命周期((options: PageOptions) => {
  if (options.id) loadData(options.id);
  else loadData();
});

/** 页面显示：返回刷新、登录态刷新等 */
页面生命周期(() => {
  // 按需刷新
});

/** 下拉刷新 */
onPullDownRefresh(async () => {
  try {
    await refreshData();
  } finally {
    uni.stopPullDownRefresh();
  }
});

/** 上拉加载（长列表用 useZPaging 时由组件回调） */
onReachBottom(() => {
  loadMore();
});

/** 卸载：清理定时器、事件监听 */
onUnload(() => {
  cleanup();
});

async function loadData(id?: string) {
  loading.value = true;
  error.value = '';
  try {
    // const data = await getXxxDetail(id!);
    // detail.value = data;
    void id; // TODO: 替换为真实接口调用，禁止 原生请求
  } catch (err) {
    error.value = '加载失败，请稍后重试';
  } finally {
    loading.value = false;
  }
}

async function refreshData() {
  await loadData();
}

async function loadMore() {
  if (loading.value) return;
  // 优先复用 useZPaging
}

function handleRetry() {
  loadData();
}

function onBack() {
  uni.navigateBack();
}

function cleanup() {
  // clearTimeout / clearInterval / uni.offEvent
}
</script>

<style scoped lang="scss">
.page-template {
  min-height: 100vh;
  padding: 24rpx;
  box-sizing: border-box;

  &__loading,
  &__empty,
  &__error {
    min-height: 300rpx;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    font-size: 28rpx;
    color: var(--color-text-secondary);
  }

  &__retry {
    margin-top: 24rpx;
  }

  &__content {
    width: 100%;
  }
}
</style>
```

> 注：本项目用约定式路由，页面 `definePage` / `<route>` 宏的配置会自动生成到 `src/<路由配置>`（由 `<路由配置源>` + vite 插件处理）。复杂路由配置仍以 `<路由配置源>` 为准。

## 使用规则（编码前必检）

```text
[ ] 页面归属：主包 src/pages/ 还是模块 src/<MODULES>/<Pkg>/pages/
[ ] 路由配置：<路由配置源> 是否需要登记（禁手改 src/<路由配置>）
[ ] 是否需要登录校验（路由拦截器 LOGIN_STRATEGY）
[ ] 是否需要模块（主包体积限制）
[ ] 是否需要 tabBar 配置
[ ] 是否有页面参数（页面生命周期 options）
[ ] 是否有 loading / empty / error 三态
[ ] 是否有下拉刷新（需 <路由配置源> enablePullDownRefresh）
[ ] 长列表是否复用 src/hooks/useZPaging
[ ] 是否需要 页面生命周期 返回刷新
[ ] 是否涉及 H5 / 小程序 / App / 鸿蒙 差异（平台分支）
[ ] 导航栏是否用 <NAVBAR>
[ ] 是否需要真机验证
```

## 禁止事项

```text
1. 禁止页面直接调用 原生请求；走 src/api。
2. 禁止手改 src/<路由配置>；改 <路由配置源>。
3. 禁止页面写大量复杂业务逻辑；复杂逻辑进 src/hooks 或 src/services。
4. 禁止散落 storage key；状态走 src/store（<STORE_LAYER> 统一隔离）。
5. 禁止直接写生产接口地址。
6. 禁止默认使用 window / document / localStorage（平台分支隔离）。
7. 禁止不处理 loading / empty / error。
8. 禁止导航栏不用 <NAVBAR> 自定义第三方导航栏。
9. 禁止硬编码颜色（`#fff`/`#333`/`#666`/`#999`/`#f8f8f8`），用 `$ui-*` 别名或 `var(--color-*)`。
```
