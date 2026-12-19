# Huida Web Admin

Huida 企业 AI 副驾驶前端：Vue 3.5 + TypeScript + Naive UI + Vite。

## 页面

- 登录与网关 JWT 会话
- 知识库 / 文档解析与切片预览
- 智能副驾驶（RAG / Text2SQL / MCP HITL / SSE Token 流）
- 人工审批工作台
- 线索与评测监控

## 开发

```bash
pnpm install
pnpm dev
pnpm type-check
pnpm build
```

## API 类型

`src/api/openapi.d.ts` 由 FastAPI OpenAPI 生成：

```bash
pnpm api:types
```

业务客户端 `rag.ts` / `agent.ts` 直接消费生成类型，避免手工 interface 漂移。

## E2E

```bash
pnpm exec playwright test
```

完整双后端 E2E 见仓库根目录 `.github/workflows/ci.yml` 的 `e2e-ci`。
