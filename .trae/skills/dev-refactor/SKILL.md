---
name: dev-refactor
description: "多技术栈架构重构与性能优化工作流。触发词：重构、优化、性能优化、包体优化、慢查询优化、结构拆分、收敛。"
---

# Refactor（Tool Adapter · 引用 `.agents/workflows/refactor.md`）

> 薄入口：主流程定义在 `.agents/workflows/refactor.md`。通过 `pnpm ai:setup-adapters` 自动同步各端入口。

## 执行流程

1. 读主流程：`.agents/workflows/refactor.md`
2. 读必读 skills：`workflow-orchestration-skill.md`、`review-skill.md`、`testing-skill.md`
3. 按重构目标按需补充：
   - 前端模块/状态重构：`react-typescript-skill.md` 或 `vue3-typescript-skill.md`、`performance-skill.md`
   - 后端分层/异步队列/并发重构：`nodejs-fastify-nestjs-skill.md` / `python-fastapi-skill.md` / `java-springboot-skill.md`
   - SQL 慢查询/索引/缓存重构：`relational-sql-migration-skill.md`、`redis-cache-queue-skill.md`
   - 大规模依赖升级或迁移：`migration-skill.md`
4. 严守等价性保障（重构前后测试基线全绿），输出标准五项。

## 强制约束

- 不手改生成文件（清单见 `.agents/rules/generated-files-rules.md`）。
- 高风险链路（认证/支付/订单/多租户隔离/全局网关）重构必须标记 **High Risk** 并附回滚路径。
