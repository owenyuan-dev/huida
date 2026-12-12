---
name: dev-development
description: "多技术栈通用主开发工作流（覆盖新功能/PRD/新页面/新接口/全栈模块/需求分析）。触发词：新功能、PRD、新需求、新页面、新组件、新接口、需求分析。（开发前技术评审走 dev-pre-development-review。）"
---

# Development（Tool Adapter · 引用 `.agents/workflows/development.md`）

> 薄入口：主流程定义在 `.agents/workflows/development.md`。本文件为单一源，通过 `pnpm ai:setup-adapters` 自动同步至各 AI 编码工具入口。

## 执行流程

1. 读主流程：`.agents/workflows/development.md` 与 `.agents/project/` 项目事实源
2. 读必读 skills：`workflow-orchestration-skill.md`、`api-skill.md`
3. 按项目已安装的 Flavor（见 `.agents/stack-profile.json`）按需加载技术栈专属 Skills：
   - **React / Next.js**：`react-typescript-skill.md`、`nextjs-app-router-skill.md`、`react-state-query-skill.md`
   - **Vue3 / Admin / uni-app**：`vue3-typescript-skill.md`、`pinia-skill.md`、`composables-skill.md`（及对应端路由/UI skill）
   - **Node / Python / Java 后端**：`nodejs-fastify-nestjs-skill.md` / `python-fastapi-skill.md` / `java-springboot-skill.md`
   - **数据库与 Redis 队列**：`relational-sql-migration-skill.md`、`redis-cache-queue-skill.md`
   - **全栈跨端需求**：`fullstack-contract-delivery-skill.md`、`fullstack-auth-security-skill.md`、`fullstack-streaming-ai-skill.md`
4. 六阶段推进，遵守分级确认门禁；编码完成后执行 `dev-code-review` 自审（CRITICAL 清零），产出标准五项（Summary / Changed Files / Platform Risks / Tests & Validation / Human Review Focus）。

## 强制约束

- 契约先行：跨前后端需求严守「Schema 迁移 → 共享契约 → 后端实现与单测 → 前端接入 → 类型回归」顺序，禁止无意义字段重命名胶水。
- 不手改生成文件（清单见 `.agents/rules/generated-files-rules.md`）。
- 高风险链路（认证/支付/退款/多租户隔离/权限/迁移）必须读 `core/security-skill.md` 并标记 **High Risk** + 人工复核。
