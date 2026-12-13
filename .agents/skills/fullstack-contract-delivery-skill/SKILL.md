---
name: fullstack-contract-delivery-skill
description: Use when building end-to-end fullstack features spanning database, backend APIs (Node/Python/Java), and frontend clients (React/Next.js/Vue/uni-app). Enforces contract-first vertical slice delivery, int64 ID safety, and trace propagation.
metadata:
  applicable_flavors: "fullstack,react-nextjs,backend-node,backend-python,backend-java"
---

# 全栈契约先行与垂直切片交付规范

## 1. 全栈功能标准交付五步法（严禁倒序跳步）

开发任何跨前后端的新功能或字段变更时，AI 必须严格按以下垂直切片顺序执行并逐步验证：

1. **Step 1 · 数据模型与迁移**：更新 Schema 并生成版本化迁移文件，核对字段类型、默认值与联合索引（读 `governance-skill/references/migration-skill/migration-skill.md`）。
2. **Step 2 · 共享契约定义（Single Source of Truth）**：
   - **TS 全栈 Monorepo**：先在 `packages/contract` 定义入参/出参 **Zod Schema** 并导出静态类型；
   - **异构语言栈（Python FastAPI / Java Spring Boot + 前端）**：先在后端 Pydantic / Spring Doc 明确定义 OpenAPI 3.1 Schema，通过生成脚本自动同步前端 TS 类型，**严禁前端手抄一份平行的 interface**。
3. **Step 3 · 后端实现与接口注入单测**：完成 Service + Route/Controller，使用无端口注入（Fastify `app.inject` / FastAPI `ASGITransport` / Spring `MockMvc`）跑通正向与鉴权/越权异常单测。
4. **Step 4 · 前端状态接入与三态 UI**：前端直接绑定契约类型与 Query Key，**必须完整处理四种界面态**：`Loading 骨架态`、`Empty 空数据引导态`、`Error 可重试错误态`、`Success 正常态`。
5. **Step 5 · 全链路回归校验**：依次跑通后端测试 + 前端 `type-check`（顺着编译报错一次性修完所有受影响消费方）。

## 2. 跨语言边界三大血泪红线

1. **64 位雪花 ID / 大整数必须全链路 `string` 传输**：
   - JavaScript `Number.MAX_SAFE_INTEGER` 仅为 $2^{53}-1$（16 位），Java `Long` / Postgres `BIGINT` 19 位雪花 ID 一旦按 JSON number 传给前端，末三位会被静默四舍五入导致查错单、退错款！
   - **硬规定**：跨 HTTP JSON 传输的业务 ID 一律序列化为 `string`（或使用 `cuid / uuid` 字符串主键）。
2. **字段全链路同名，禁止无意义前端重命名**：
   - 除格式化展示（金额分转元、UTC 时间格式化、枚举翻译）外，前端严禁写 `{ userName: res.user_name }` 之类的纯重命名胶水对象；命名风格转换（如后端 `snake_case` ↔ 前端 `camelCase`）若需要，统一在序列化配置层（Pydantic `alias_generator` / Jackson）一次性声明。
3. **统一错误信封与 `X-Request-ID` 全链路贯通**：
   - 所有非 2xx 响应统一返回 `{ code: string, message: string, requestId: string }`；
   - 前端请求拦截器报错弹窗在开发环境/管理后台附带 `requestId`，一键在后端结构化日志与 Langfuse/Sentry 中秒级定位全链路日志。
