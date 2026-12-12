# API Standard

> 来源：`docs/guide/06-http-and-store.md`、`docs/guide/15-type-system.md`、`src/http/CLAUDE.md`、`src/api/CLAUDE.md`
> 最后校准：2026-06-30

## 请求层

统一使用 `<HTTP_LAYER>` 导出的 `http` 实例：

```ts
import { http } from '@/http/alova';

http.Get<ResultVO>('/path');
http.Post<ResultVO>('/path', params);
```

页面、组件、hooks 不直接调用 `原生请求`。

## API 目录

- API 函数放 `src/api/*.ts`。
- 一个业务域一个文件，文件名使用语义化 camelCase。
- API 函数返回类型使用 `http.Get<T>` / `http.Post<T>` 泛型。
- 不返回 `any`。

## meta 约定

业务通过 `config.meta` 控制请求行为，不在调用方手写 token、域名、拦截逻辑。

常见字段：

- `ignoreAuth`
- `toast`
- `domain`
- `withToken`
- `extendHeaders`
- `extendResHeaders`
- `isReturnRawResponse`
- `rawResponse`

上传/下载使用 `requestType`。

## Token 与错误

- 单 token 模式：`accessToken`。
- token 有效性使用实时时间判断。
- 401 / 业务码 401 / 业务码 2002 触发登录失效链路。
- 公开接口和白名单接口的 401 不清理会话。
- 需要自行处理错误时设置 `meta: { toast: false }`。

## 类型边界

| 目录 | 职责 |
| --- | --- |
| `src/typings/` | 手写业务类型，按业务域维护 |
| `src/types/` | 自动生成类型，禁手改 |

分页优先复用共享类型，如 `PageParams` / `PageResult<T>`。

字段全链路对齐：UI 字段名 = 接口字段名 = 类型字段名，三者同名；接口字段变更后跑 `pnpm type-check` 驱动全链路更新。映射红线见 `.agents/rules/project-rules.md`，做法见 `.agents/skills/core/api-skill.md` §10。

## OpenAPI

- 接口类型更新命令：`pnpm openapi`。
- 生成内容进入 `src/types/` 时禁止手改。
- 当前 API 与手写类型需要 Review 核对契约一致性。

## 规则引用

- API / HTTP 层级红线见 `.agents/rules/project-rules.md`。
- 生成类型红线见 `.agents/rules/generated-files-rules.md`。
- 登录、支付、订单、钱包、优惠券等接口变更见 `.agents/rules/high-risk-rules.md`。

本文件只记录 API 事实和约定细节；禁止事项以 rules 为准，避免重复维护。
