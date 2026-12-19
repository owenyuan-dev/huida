# Huida Web 基础单测（Proposal）

> 变更标识：`huida-frontend-tests`
> 状态：`IN PROGRESS`
> 创建时间：2026-12-18
> 风险等级：低（仅测试与脚本）
> 关联计划：`gongzuo/04-project-portfolios/2026-12-18-huida-monoops-fix-plan.md`（H5.1）

## 1. 背景

H2 已抽出 `web/src/lib/sse.ts` 与 `web/src/lib/http.ts`，但无回归测试。SSE 分片与 UTF-8 多字节边界是最容易回归的部分。

## 2. 目标

- 使用 Node 内置 `node:test` + `--experimental-strip-types`，不新增依赖。
- 覆盖：
  - SSE event/data 解析；
  - 跨 chunk、UTF-8 多字节、注释块；
  - 错误详情字段优先级与回退。

## 3. 非目标

- 不引入 Vitest/Playwright。
- 不覆盖 Vue 组件渲染。

## 4. 验收

- `cd web && pnpm run test:unit` 通过。
- `pnpm run typecheck` 不受影响。
