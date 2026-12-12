# `.agents/templates/hook-template.md`

> Composable / Hook 模板。配套 `.agents/skills/core/composables-skill.md`。
> **技术栈对齐**：项目用 `src/hooks/`（禁止 `src/composables`），命名 `useXxx.ts`。复杂业务流程进 `src/services/`，hook 编排 service + 状态。
> 复制为 `src/hooks/use<Name>.ts` 后替换 `<...>` 占位符。

## Hook 模板

```ts
import type { XxxItem } from '@/typings/<module>';
import { getXxxList } from '@/api/<module>';
import { computed, ref } from 'vue';

/**
 * Hook 说明：
 * - 名称：use<Name>
 * - 作用：<解决什么问题>
 * - 是否依赖页面生命周期：是 / 否
 * - 是否依赖 <FRAMEWORK> API：是 / 否
 * - 是否涉及接口请求：是 / 否
 * - 是否涉及登录 / 权限 / 支付 / 上传等高风险能力：<是/否>
 */

export interface UseXxxOptions {
  /** 是否立即加载 */
  immediate?: boolean;
  /** 分页大小 */
  pageSize?: number;
}

export function useXxx(options: UseXxxOptions = {}) {
  const { immediate = false, pageSize = 20 } = options;

  // ─── State ───
  const loading = ref(false);
  const error = ref('');
  const list = ref<XxxItem[]>([]);
  const pageNo = ref(1);
  const hasMore = ref(true);

  // ─── Computed ───
  const isEmpty = computed(() => !loading.value && !error.value && list.value.length === 0);
  const finished = computed(() => !hasMore.value);

  // ─── 数据加载（调用 src/api，禁止 原生请求）───
  async function loadData(reset = false) {
    if (loading.value) return;
    if (!hasMore.value && !reset) return;

    loading.value = true;
    error.value = '';
    try {
      if (reset) {
        pageNo.value = 1;
        hasMore.value = true;
      }
      const res = await getXxxList({ pageNo: pageNo.value, pageSize });
      list.value = reset ? res.list : [...list.value, ...res.list];
      hasMore.value = res.hasMore;
      pageNo.value += 1;
    } catch (err) {
      error.value = '加载失败';
    } finally {
      loading.value = false;
    }
  }

  function refresh() {
    return loadData(true);
  }

  function loadMore() {
    return loadData(false);
  }

  function reset() {
    loading.value = false;
    error.value = '';
    list.value = [];
    pageNo.value = 1;
    hasMore.value = true;
  }

  /** 清理副作用：timer / event listener / subscription */
  function cleanup() {
    // clearTimeout(timer); uni.offEvent(...);
  }

  if (immediate) loadData(true);

  return {
    loading,
    error,
    list,
    pageNo,
    hasMore,
    isEmpty,
    finished,
    loadData,
    refresh,
    loadMore,
    reset,
    cleanup,
  };
}
```

## 长列表分页：优先复用 useZPaging

> 项目已封装 `src/hooks/useZPaging.ts`（配合 z-paging 组件）。新增长列表分页**优先复用它**，不要重写分页状态机。

```ts
// 参考 src/hooks/useZPaging.ts 与现有列表页用法
```

## 页面中使用（生命周期内清理副作用）

```ts
import { onUnload } from '@dcloudio/<FRAMEWORK>';
import { useXxx } from '@/hooks/useXxx';

const { loading, list, isEmpty, refresh, loadMore, cleanup } = useXxx({ immediate: true, pageSize: 20 });

onUnload(() => {
  cleanup();
});
```

## 适合抽成 Hook 的场景

```text
适合：
- 分页列表（优先复用 useZPaging）
- 下拉刷新 / 上拉加载
- 表单提交 / 防重复提交
- 登录检查 / 权限判断
- 倒计时 / 轮询
- 上传 / 选择图片 / 定位
- 支付流程包装（usePay）
- IM 登录协调（useIMLogin）
- 邀请 / 口令流程（useInviteCodeFlow）

不适合：
- 只有一个按钮点击逻辑
- 简单 ref 状态
- 只使用一次的极小逻辑
- 强绑定单个组件 UI 的逻辑
```

## 命名规范

```text
文件：src/hooks/useXxx.ts（禁止 src/composables/）
命名：useXxx（useZPaging / usePay / useAuth / useIMLogin）
目录：通用 hook 放 src/hooks/，大模块可建子目录（如 src/hooks/CouponRedemption/、src/hooks/common/）
```

## AI 生成 Hook 时必须输出

```md
## Hook 说明
## 使用场景
## 参数类型
## 返回值
## 核心逻辑
## 页面调用示例
## 副作用清理
## Tests / Validation
## Human Review Focus（支付/登录/权限等高风险 hook 必填）
```

## 禁止事项

```text
1. 禁止目录用 src/composables（通用 VAF 残留）；本项目是 src/hooks。
2. 禁止 hook 内直接调用 原生请求；走 src/api。
3. 禁止把所有页面逻辑无脑抽 hook。
4. 禁止 hook 返回一大堆无关状态。
5. 禁止 hook 内部强依赖某个页面路径 / 跳转。
6. 禁止 hook 中直接修改组件 props。
7. 禁止不清理定时器 / 事件监听（onUnload 调 cleanup）。
8. 禁止使用 any。
```
