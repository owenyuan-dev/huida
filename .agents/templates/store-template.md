# `.agents/templates/store-template.md`

> Pinia <BUSINESS_DOMAINS> 模板。配套 `.agents/skills/core/pinia-skill.md`、`.agents/project/state-standard.md`。
> **技术栈对齐**：`src/store/`（单数，禁止 `src/stores`）、Setup <BUSINESS_DOMAINS>（composition API）、`src/enum/stores.ts` 集中管理 Pinia ID、持久化由 `src/store/<STORE_LAYER>.ts` 插件统一处理（按项目/租户隔离）。
> 复制为 `src/store/<module>.ts` 后替换 `<...>` 占位符。

## Setup <BUSINESS_DOMAINS> 模板

```ts
import type { XxxItem, XxxDetail } from '@/typings/<module>';
import { StoreName } from '@/enum/stores';
import { defineStore } from 'pinia';
import { computed, ref } from 'vue';

/**
 * <BUSINESS_DOMAINS> 说明：
 * - <BUSINESS_DOMAINS> 名称：<模块><BUSINESS_DOMAINS>
 * - 所属业务：<业务域>
 * - 是否全局状态：是 / 否
 * - 是否需要持久化：是（<STORE_LAYER> 自动按项目隔离）/ 否
 * - 是否涉及核心链路：<登录/权限/支付/订单/钱包/...>
 */

export const useXxxStore = defineStore(StoreName.Xxx, () => {
  // ─── State ───
  const loading = ref(false);
  const currentId = ref<string>('');
  const list = ref<XxxItem[]>([]);
  const detail = ref<XxxDetail | null>(null);

  // ─── Getters（computed，不产生副作用）───
  const hasList = computed(() => list.value.length > 0);

  // ─── Actions ───
  function setList(next: XxxItem[]) {
    list.value = next;
  }

  function setDetail(next: XxxDetail | null) {
    detail.value = next;
  }

  function setCurrentId(id: string) {
    currentId.value = id;
  }

  /** 重置当前模块状态（切换业务上下文时调用） */
  function reset() {
    loading.value = false;
    currentId.value = '';
    list.value = [];
    detail.value = null;
  }

  /** 完整重置（退出登录 / 切换账号 / 清理缓存时调用） */
  function resetAll() {
    reset();
  }

  return {
    loading,
    currentId,
    list,
    detail,
    hasList,
    setList,
    setDetail,
    setCurrentId,
    reset,
    resetAll,
  };
});
```

## 持久化（<STORE_LAYER> 插件）

> 持久化由 `src/store/<STORE_LAYER>.ts` 统一管理，按 `${project}_` 前缀隔离多项目/租户。**不要**在 store 内手写 `uni.setStorageSync`（token store 因历史原因显式 storage，新 store 走插件）。

需要持久化的 store，在 `src/store/index.ts` 注册时声明持久化配置（参考现有 `user.ts` / `appUpdate.ts`）：

```ts
// src/store/index.ts 注册示例（实际以现有写法为准）
// <STORE_LAYER> 插件会根据配置自动读写 storage，key 带 project 前缀
```

## Pinia ID（集中管理）

> Pinia ID 统一在 `src/enum/stores.ts` 的 `StoreName` 枚举中定义（`jw-store-xxx`），**不要**在 defineStore 第一个参数写裸字符串。

```ts
// src/enum/stores.ts（已有，新增 store 时在此追加）
export const enum StoreName {
  // ... 已有
  Xxx = 'jw-store-xxx',
}
```

## 页面 / hook 中使用

```ts
import { storeToRefs } from 'pinia';
import { useXxxStore } from '@/store/<module>';

const xxxStore = useXxxStore();
// 响应式解构用 storeToRefs
const { list, loading, hasList } = storeToRefs(xxxStore);
// action 直接解构
const { setList, reset } = xxxStore;
```

## 什么状态适合放 <BUSINESS_DOMAINS>

```text
适合：
- 用户信息、登录态、token 相关
- App 全局配置、主题
- 购物车、多页面共享的订单/钱包状态
- 权限信息、IM 用户凭证
- 跨页面缓存数据

不适合（留在页面 / hook 局部状态）：
- 单页面 loading / 弹窗开关 / tab 切换
- 单个表单临时数据
- 单个列表的普通分页状态
- 只在一个组件使用的数据
```

## AI 生成 <BUSINESS_DOMAINS> 时必须输出

```md
## <BUSINESS_DOMAINS> Scope
## State（类型）
## Getters
## Actions
## Persistence（是否持久化 / 是否租户隔离）
## Reset Strategy（退出登录是否清理）
## Integration Points
## Risk Level
## Tests / Validation
## Human Review Focus（token/user/wallet/order 等高风险 store 必填）
```

## 禁止事项

```text
1. 禁止目录用 src/stores（通用 VAF 残留）；本项目是 src/store。
2. 禁止用 Options API 写新 store；统一 Setup <BUSINESS_DOMAINS>（composition API）。
3. 禁止在 defineStore 写裸字符串 ID；用 src/enum/stores.ts 的 StoreName。
4. 禁止把单页面 UI 状态（弹窗/loading/tab）放入全局 store。
5. 禁止 store 直接承担复杂页面跳转 / UI 逻辑（复杂流程进 services/）。
6. 禁止无类型 state、使用 any。
7. 禁止手写散落 storage key；持久化走 <STORE_LAYER> 插件并按项目隔离。
8. 禁止退出登录不清理 token/user/wallet 等敏感 store。
9. 禁止无说明修改全局 store / 高风险 store。
```
