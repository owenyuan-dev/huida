# Huida 登录/角色菜单 Playwright 冒烟（Proposal）

> 变更标识：`h5-playwright-auth-smoke`
> 状态：`READY FOR REVIEW`
> 创建时间：2026-12-18
> 风险等级：低（新增 E2E 与脚本）
> 关联计划：`gongzuo/04-project-portfolios/2026-12-18-huida-monoops-fix-plan.md`（H5.2）

## 1. 背景

H1 已完成网关 JWT 登录与角色菜单，但此前只有接口级验证，没有浏览器级回归。本机缺少 Chromium 运行库，改用官方 Playwright Docker 镜像完成验证。

## 2. 方案

- 新增 `web/playwright.config.ts`：
  - `baseURL` 默认 `http://127.0.0.1:8001`，可用 `E2E_BASE_URL` 覆盖；
  - `locale: zh-CN`，与当前中文业务页一致；
  - Chromium Desktop。
- 新增 `web/e2e/auth.spec.ts`：
  - admin 登录后可见知识库、Agent、系统设置；
  - staff 登录后仅见问答，未见知识库/Agent。
- 增加脚本：
  - `pnpm run test:e2e`
  - `pnpm run test:e2e:docker`（使用 `mcr.microsoft.com/playwright:v1.66.0-noble`）

## 3. 验收

- Docker 内 Chromium 真实执行 2 条用例，全部通过。
- `vue-tsc`、`vite build` 不受影响。
