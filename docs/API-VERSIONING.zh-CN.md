# API 版本化与弃用策略

> 适用范围：Python AI 引擎 `/api/v1/*` 与 Java 网关 `/api/gateway/*`
> 当前稳定版本：`v1`

## 1. 稳定承诺

- `/api/v1` 为 v2.1 的稳定契约；新增字段保持向后兼容，不移除既有必填字段。
- Java 网关 `/api/gateway/*` 视为 v1 面向前端的稳定路由，变更需同步 OpenAPI/前端类型。
- 所有 `/api/v1` 响应带 `X-API-Version: v1`；Java 网关 `/api/*` 同样返回该头。

## 2. 弃用流程

1. 在 OpenAPI/文档中标注 `deprecated: true` 与替代路由。
2. 响应头返回：
   - `Deprecation: true`
   - `Sunset: <RFC 8594 日期>`
   - `Link: <替代接口>; rel="successor-version"`
3. 弃用窗口不少于 **90 天** 且跨至少一个次版本。
4. 到期后才可移除；移除属于破坏性变更，必须发布新主版本前缀（如 `/api/v2`）。

## 3. 实现入口

- Python：`src/huida/api/middleware.py` 中 `DEPRECATED_ROUTES` 映射与响应头注入。
- Java：`RequestTraceFilter` 统一注入 `X-API-Version`。

## 4. 兼容性检查

- 前端 `web/src/api/openapi.d.ts` 由 OpenAPI 生成，契约变更必须先更新生成类型。
- CI 的 Python/Java/Web 门禁与 E2E 覆盖 v1 主链路。
