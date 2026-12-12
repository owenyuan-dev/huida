# `.agents/templates/api-template.md`

> API 接口模板。配套 `.agents/skills/core/api-skill.md`、`.agents/workflows/development.md`。
> **技术栈对齐**：<HTTP_LIB>(`src/http`) + `src/api`，手写类型 `src/typings/`，生成类型 `src/types/`（禁手改）。
> 复制为 `src/api/<module>.ts` 后替换 `<...>` 占位符。

## 接口枚举与函数

```ts
import { http } from '@/http/alova';
import type { XxxDetailVO, XxxListParams, XxxListResult } from '@/typings/<module>';

/**
 * 模块说明：
 * - 模块名称：<模块名>
 * - 所属业务：<业务域>
 * - 是否需要登录：是（默认）/ 否（用 meta.ignoreAuth）
 * - 是否涉及核心链路：<登录/支付/订单/钱包/优惠券/权限/...>
 */

/** 接口路径枚举，集中管理，避免散落字符串 */
const enum XxxApi {
  /** 列表 */
  List = '/api/app/<module>/list',
  /** 详情 */
  Detail = '/api/app/<module>/detail',
  /** 新建 */
  Create = '/api/app/<module>/create',
  /** 更新 */
  Update = '/api/app/<module>/update',
  /** 删除 */
  Delete = '/api/app/<module>/delete',
}

/** 查询列表 */
export function getXxxList(params: XxxListParams) {
  return <HTTP_CALLER>.get<XxxListResult>(XxxApi.List, { params });
}

/** 查询详情 */
export function getXxxDetail(id: string) {
  return <HTTP_CALLER>.get<XxxDetailVO>(`${XxxApi.Detail}/${id}`);
}

/** 新建（POST，传 body） */
export function createXxx(data: XxxCreateParams) {
  return <HTTP_CALLER>.post<{ id: string }>(XxxApi.Create, data);
}

/** 更新 */
export function updateXxx(data: XxxUpdateParams) {
  return <HTTP_CALLER>.post<boolean>(XxxApi.Update, data);
}

/** 删除 */
export function deleteXxx(id: string) {
  return <HTTP_CALLER>.post<boolean>(XxxApi.Delete, { id });
}
```

## meta 控制请求行为（常用）

> 业务通过 `config.meta` 控制，不在调用方改拦截器。详见 `.agents/skills/core/api-skill.md` 第 6 节。

```ts
// 公开接口（跳过 token / 登录失效链路）
<HTTP_CALLER>.get<XxxVO>(XxxApi.Public, { params, meta: { ignoreAuth: true } });

// 页面自行处理错误（不自动 toast）
<HTTP_CALLER>.get<XxxVO>(XxxApi.Silent, { params, meta: { toast: false } });

// 动态域名（指向 <HTTP_LAYER> 的 API_DOMAINS）
<HTTP_CALLER>.get<XxxVO>(XxxApi.Cross, { params, meta: { domain: 'xxx' } });
```

## 上传 / 下载

```ts
// 上传（走 http 层 requestType，不绕过 <HTTP_LIB> 实例）
http.Post(XxxApi.Upload, formData, { requestType: 'upload' });

// 下载
http.Get(XxxApi.Download, { requestType: 'download' });

// COS 直传 / 需要原始响应头：用 rawResponse / extendResHeaders
```

## 类型组织（边界）

```text
src/typings/                  手写业务类型（人工维护）
src/typings/shared/           跨域共享类型（分页 PageParams/PageResult<T> 等）
src/typings/<module>/         模块专属手写类型
src/types/                    OpenAPI 自动生成（pnpm openapi），禁手改
```

> **规则**：手写类型进 `src/typings/`，生成类型进 `src/types/`。分页优先复用 `src/typings/shared/pagination.ts` 的 `PageParams` / `PageResult<T>`，不重复定义。

## 命名规范

```text
getXxx / getXxxList     查询（<HTTP_CALLER>.get<T>）
createXxx               新建（<HTTP_CALLER>.post<T>）
updateXxx               更新（<HTTP_CALLER>.post<T>）
deleteXxx / removeXxx   删除（<HTTP_CALLER>.post<T>）
submitXxx / cancelXxx   提交 / 取消
uploadXxx / downloadXxx 上传 / 下载
```

## 页面调用示例（页面禁止直连 原生请求）

```ts
import { ref } from 'vue';
import { getXxxDetail, type XxxDetailVO } from '@/api/<module>';

const loading = ref(false);
const detail = ref<XxxDetailVO | null>(null);

async function loadDetail(id: string) {
  loading.value = true;
  try {
    detail.value = await getXxxDetail(id);
  } catch (error) {
    // 通用错误已由请求层 toast；此处仅处理页面特有逻辑
  } finally {
    loading.value = false;
  }
}
```

## AI 生成 API 时必须输出

```md
## API Scope
## Endpoint List（路径枚举）
## Request Types / Response Types（标注 src/typings 手写 vs src/types 生成）
## <HTTP_LIB> Usage（<HTTP_CALLER>.get<T> / <HTTP_CALLER>.post<T> / meta）
## Error Handling
## Integration Points（调用方页面 / hook / service）
## Tests / Validation
## Human Review Focus（支付/订单/钱包/登录等高风险接口必填）
```

## 禁止事项

```text
1. 禁止页面 / 组件 / hook 直接调用 原生请求。
2. 禁止自封装 request.ts（通用 VAF 残留）；统一用 src/http/alova 的 http 实例。
3. 禁止 API 返回 any、参数用 any。
4. 禁止手写类型写入 src/types/（那是自动生成目录）。
5. 禁止调用方手写 token、baseURL、401 跳登录（属请求层职责）。
6. 禁止为新接口默认开启 GET 缓存（项目全局 cacheFor:0）。
7. 禁止硬编码生产 baseURL / 真实 AppID。
8. 禁止无说明修改 <HTTP_LAYER> / interceptor.ts / token 链路。
```
