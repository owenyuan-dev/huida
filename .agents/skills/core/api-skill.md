---
applicable_flavors: [<FRAMEWORK>, admin-naive]
---

# API Skill

## 1. Skill 目标

本 Skill 用于规范本项目 API 接口封装、<HTTP_LIB> 请求调用、接口类型、错误处理、Token 链路、上传下载、分页和 API Review。

本项目请求层不是通用 `request.ts` 模板，而是：

```text
<HTTP_LAYER>       <HTTP_LIB> HTTP 实例
src/http/interceptor.ts 请求拦截器
src/api/                业务 API 函数
src/typings/            手写业务类型
src/types/              自动生成类型，不手改
```

AI 必须遵守：页面和组件不直接调用 `原生请求`，业务请求统一通过 `src/api/*` 和 `http` 实例。

## 2. 适用场景

- 新增 API。
- 修改 API 参数或返回。
- 接口联调。
- 分页接口。
- 上传 / 下载接口。
- 登录、Token、权限相关接口。
- 支付、订单、钱包、优惠券、退款接口。
- API 类型治理。
- API Review。

### 不适用

- 状态管理与持久化 → `pinia-skill.md`
- UI 层错误展示、空态、loading 样式 → `ui-style-skill.md`
- 组件 Props / Emits / Slots 约束 → `component-skill.md`
- 上传 / 下载的原生能力适配 → `nativebridge-skill.md`

## 3. 本项目 API 结构

API 文件：

```text
src/api/login.ts
src/api/home.ts
src/api/live.ts
src/api/im.ts
src/api/message.ts
src/api/goods.ts
src/api/order.ts
src/api/afterSaleOrder.ts
src/api/coupon.ts
src/api/marketing.ts
src/api/money.ts
src/api/app.ts
...
```

类型文件：

```text
src/typings/                 手写业务类型
src/typings/shared/          跨域共享类型
src/typings/auth/
src/typings/mall/
src/typings/live/
src/typings/liveExtend/
src/typings/marketing/
src/typings/home/
src/types/                   自动生成，不手改
```

HTTP 层：

```text
<HTTP_LAYER>
src/http/types.ts
src/http/tools/enum.ts
src/http/tools/queryString.ts
```

## 4. 基础规则

1. 页面、组件、hook 不直接调用 `原生请求`。
2. API 函数必须放在 `src/api/` 对应业务域文件。
3. API 函数使用 `<HTTP_CALLER>.get<T>`、`<HTTP_CALLER>.post<T>`、`http.Put<T>`、`http.Delete<T>`。
4. API 返回类型禁止 `any`。
5. 手写业务类型放 `src/typings/`，不放 `src/types/`。
6. `src/types/` 为生成文件，不手改。
7. 不在调用方手写 token、baseURL、401 跳登录。
8. 不为新接口默认开启 GET 缓存。
9. 修改 `<HTTP_LAYER>`、token、登录失效链路必须标记 High Risk。
10. 支付、订单、钱包、优惠券、退款接口必须人工 Review。

## 5. <HTTP_LIB> 调用规范

示例：

```ts
import { http } from '@/http/alova'
import type { GoodsDetailVO } from '@/typings/mall'

export function getGoodsDetail(id: string) {
  return <HTTP_CALLER>.get<GoodsDetailVO>(`/goods/${id}`)
}
```

POST 示例：

```ts
export interface SubmitOrderParams {
  addressId: string
  goodsList: OrderGoodsItem[]
}

export function submitOrder(data: SubmitOrderParams) {
  return <HTTP_CALLER>.post<SubmitOrderResult>('/order/submit', data)
}
```

规则：

- 查询使用 `<HTTP_CALLER>.get<T>`。
- 提交使用 `<HTTP_CALLER>.post<T>`。
- 参数类型必须明确。
- 返回类型必须明确。
- API 函数只做请求封装，不写页面 UI 逻辑。

## 6. 请求 meta 规范

业务通过 `config.meta` 控制请求行为，不在调用方改拦截器。

常用字段：

| meta 字段 | 作用 |
| --- | --- |
| `ignoreAuth` | 公开接口，跳过 token 注入和登录失效链路 |
| `toast` | 错误是否自动 toast，默认 true |
| `domain` | 动态域名，指向 `API_DOMAINS` |
| `withToken` | 是否注入 token，默认 true |
| `extendHeaders` | 追加自定义请求头 |
| `extendResHeaders` | 将响应头字段回填进 data |
| `isReturnRawResponse` | 返回原始业务体 |
| `rawResponse` | 返回原始 response，上传 / 下载 / COS 直传 |

示例：

```ts
<HTTP_CALLER>.get<UserInfo>('/user/info', {
  meta: {
    toast: false,
  },
})
```

规则：

- 公开接口使用 `ignoreAuth`。
- 需要页面自行处理错误时设置 `toast: false`。
- 动态域名使用 `meta.domain`。
- 上传 / 下载使用 `requestType` 或 `rawResponse`，不要绕过 http 实例。
- 新增 meta 字段必须同步 `<HTTP_LAYER>` 和相关类型。

## 7. 缓存规则

项目全局已设置：

```text
cacheFor: 0
```

即默认禁用 GET 缓存，避免列表和详情读到脏数据。

规则：

- 不为新接口默认加缓存。
- 确需缓存时必须注释说明有效期和一致性风险。
- 只允许强一致要求低、调用频繁的配置类接口按需开启缓存。

示例：

```ts
<HTTP_CALLER>.get<AppConfig>('/app/config', {
  cacheFor: 60 * 1000,
})
```

## 8. Token 与登录失效

项目使用单 token 模式，核心由 `src/store/token.ts` 和 `<HTTP_LAYER>` 处理。

规则：

1. 请求层自动注入 token。
2. 页面不自己拼接 Authorization。
3. `ignoreAuth` 和白名单接口不触发会话清理。
4. 401 / 业务码 401 / 令牌过期由请求层统一处理。
5. 登录失效链路涉及 `handleAuthExpired`，修改必须 High Risk。
6. 每日续期和并发锁属于请求层职责，页面不要重复实现。

## 9. 错误处理

统一错误处理：

| 类型 | 处理 |
| --- | --- |
| HTTP 非 200 | toast 并抛错 |
| 业务码 0 / 200 | 成功，拆包返回 data |
| 业务码 401 | 登录失效链路 |
| 业务码 2002 令牌过期 | 登录失效链路 |
| 微信授权登录特定错误 | 不 toast，原样抛给页面 |
| 其他业务码 | toast message 并抛错 |
| 网络 / 超时 / DNS | 统一网络异常提示 |

规则：

- 页面不重复处理通用错误。
- 需要静默处理时用 `meta.toast: false`。
- 用户可见错误提示必须可理解。
- 不把后端原始错误直接暴露给用户。

## 10. 类型规范

类型目录边界：

| 目录 | 说明 |
| --- | --- |
| `src/typings/` | 手写业务类型，人工维护 |
| `src/types/` | 自动生成类型，不手改 |

命名建议：

```text
*Params    请求参数
*Result    返回结果
*VO        视图对象
*Item      列表项
```

分页类型：

```text
src/typings/shared/pagination.ts
PageParams
PageResult<T>
```

规则：

- API 参数和响应必须定义类型。
- 分页不重复定义，优先复用 shared 分页类型。
- 新增类型先查 `shared/` 是否已有。
- 不在页面临时定义可复用接口返回类型。
- 类型契约是字段单一事实源：UI 字段名 = 接口字段名 = 类型字段名，三者同名。

### 10.1 字段全链路对齐

- 组件 / 页面直接使用接口返回类型字段名，禁止 `{ name: data.userName }` 这类纯重命名映射（红线见 `.agents/rules/project-rules.md`「字段映射红线」）。
- 语义转换（时间格式化、单位换算、枚举映射）允许，须注释说明转换逻辑。
- 接口字段与预期不符时，优先推动后端对齐类型契约，不在前端加映射层消化差异。

### 10.2 字段变更全链路更新

后端字段调整时，用类型契约驱动全链路统一更新，不靠记忆：

```text
1. 生成类型跑 pnpm openapi（刷新 src/types）；手写类型改 src/typings
2. 跑 pnpm type-check，TS 编译器报出所有引用旧字段的使用方
3. 顺报错逐个修 hooks / 组件 / 页面，不用 as any 掩盖
4. 输出受影响清单（Changed Files / Impact Scope）
5. 高风险接口（支付 / 订单 / 钱包 / 优惠券 / 登录）变更须人工复核
```

UI 先行场景：接口未就绪时先在 `src/typings` 预定义类型，用符合类型的 Mock 数据驱动 UI（Mock 规范见 §13），接口就绪后只换 `src/api` 数据源，字段零改动。

## 11. 分页接口

分页 API 必须明确：

- 请求参数类型。
- 列表项类型。
- 返回分页结构。
- 是否支持刷新。
- 是否需要游标或 pageNo/pageSize。

页面分页逻辑遵守：

- `.agents/skills/core/<FRAMEWORK>-skill.md`
- `.agents/skills/core/composables-skill.md`

不要在 API 函数中写页面分页状态机。

## 12. 上传 / 下载

上传下载必须走 http 层配置：

```ts
http.Post('/upload', formData, {
  requestType: 'upload',
})

http.Get('/file/xxx', {
  requestType: 'download',
})
```

规则：

- 不绕过 <HTTP_LIB> 实例直接上传。
- 上传必须考虑 H5、小程序、App、鸿蒙差异。
- COS 直传、原始响应、响应头回填必须说明 `rawResponse` 或 `extendResHeaders`。
- 文件选择和权限属于 <FRAMEWORK> / nativeBridge 范畴。

## 13. Mock 和联调

Mock 规则：

- Mock 字段必须和真实类型一致。
- Mock 覆盖正常、空、异常三类。
- Mock 不污染生产代码。
- Mock 必须容易删除。

联调输出必须包含：

- 接口地址。
- 入参示例。
- 返回示例。
- 错误码。
- 登录态要求。
- 目标环境。

## 14. 高风险 API

以下变更必须标记 High Risk：

- `<HTTP_LAYER>`
- `src/http/interceptor.ts`
- `src/store/token.ts`
- `src/services/authService.ts`
- 登录、注册、认证、权限。
- 支付、订单、退款、钱包、优惠券。
- 上传、定位、推送。
- 动态域名、baseURL、生产环境。
- OpenAPI / 类型生成配置。

AI 必须输出：

```md
## Impact Scope

## Risk Level

## Regression Tests

## Human Review Focus
```

## 15. 输出格式

处理 API 任务时输出：

```md
## API Scope

## Endpoint List

## Request Types

## Response Types

## <HTTP_LIB> Usage

## Meta / Auth / Cache

## Error Handling

## Integration Points

## Tests / Validation

## Human Review Focus
```

## 16. Review Checklist

```text
[ ] 页面 / 组件是否直接调用 原生请求
[ ] API 是否在 src/api 对应业务域
[ ] 是否使用 <HTTP_CALLER>.get<T> / <HTTP_CALLER>.post<T>
[ ] 请求参数是否有类型
[ ] 响应是否有类型且非 any
[ ] 类型是否放在 src/typings 而非 src/types
[ ] 是否复用 shared 分页类型
[ ] 是否手写 token / baseURL / 401 跳转
[ ] 是否误加 cacheFor
[ ] 是否正确使用 meta.ignoreAuth / toast / domain
[ ] 是否影响登录失效链路
[ ] 是否涉及支付、订单、钱包等高风险接口
[ ] 引入新库 / 不确定 API 是否经 Context7 核查（见 mcp-tools-skill）
```

## 17. 禁止事项

- 禁止页面、组件直接写 `原生请求`。
- 禁止 API 返回 `any`。
- 禁止业务类型写入 `src/types/`。
- 禁止手改自动生成类型。
- 禁止调用方手写 token、baseURL、登录失效跳转。
- 禁止为新接口默认开启缓存。
- 禁止无说明修改 `<HTTP_LAYER>`。
- 禁止高风险接口不写回归测试和人工 Review 重点。

