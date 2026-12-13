---
metadata:
  applicable_flavors: "fullstack"
name: fullstack-testing-skill
description: "TypeScript 全栈 Monorepo（Fastify 5 + Drizzle + Next.js 16 + Vite Admin）自动化测试实战规范：Vitest + app.inject() + Playwright E2E + Playwright MCP + Drizzle 幂等 Seed。"
---

# Full-Stack TypeScript 自动化测试实战指南

本 Skill 为 `.agents/skills/testing-qa/SKILL.md` 与 `.agents/skills/testing-qa/references/browser-qa.md` 在 TypeScript 全栈 Monorepo 中的具体技术栈落地方案。

## 1. 四层测试工具栈对照

| 层级 | 具体工具与命令 | 位置 | 说明 |
| :--- | :--- | :--- | :--- |
| **L1 单元测试** | `Vitest` (`pnpm test`) + 可选 Python `ruff` / `pytest` | `packages/*/src/*.test.ts`、`apps/api/src/**/*.test.ts`、Python 服务 `tests/` | 覆盖 Zod 契约、`parseSseBuffer`、单飞 401 锁、Redis Lua 配额与数据解析/AI 编排逻辑 |
| **L2 API 集成测试** | `Vitest` + Fastify `app.inject()` | `apps/api/src/modules/<domain>/*.test.ts` | 无端口极速调用 `buildApp()`，断言状态码、`x-request-id`、越权与幂等 |
| **L3 确定性 E2E** | `@playwright/test` (`pnpm test:e2e`) | 根目录 `e2e/*.spec.ts` + `playwright.config.ts` | 只测 3–5 条核心主链路（Web PC/H5 + Admin SPA），复用 `e2e/.auth/*.json` |
| **L4 AI 交互式验收** | **Playwright MCP** (`/dev-test verify`) | 随需触发 `qa-verifier` | 实时跑真页面、查 `browser_console_messages` / `browser_network_requests` / 双视口截图 |

## 2. Drizzle 幂等测试种子规范（`pnpm db:seed`）

- 种子脚本位于 `apps/api/src/db/seed.ts`，读取 `.env` 与 `.env.test`（缺省回退安全本地开发占位密码），使用 `onConflictDoUpdate` / `onConflictDoNothing` 保证**重复执行 100% 幂等**。
- 固定维护 3 个本地测试账号（`FREE` / `PRO` / `ADMIN`），密码哈希采用与业务一致的 `bcryptjs` 生成。
- **严禁在 `NODE_ENV === "production"` 时执行种子脚本**：脚本入口必须先断言 `process.env.NODE_ENV !== "production"`，否则立即退出报错。

## 3. Playwright E2E 与 Playwright MCP 协同规范

1. **配置基线 (`playwright.config.ts`)**：
   - 读取 `.env.test` 中的 `E2E_WEB_URL` / `E2E_ADMIN_URL` / `E2E_API_URL`；
   - 定义 `desktop-chromium` (`1440x900`) 与 `mobile-h5` (`390x844`) 两个 project；若本地/CI 仅安装 Chromium，则 `mobile-h5` 使用 `...devices["Pixel 7"]`（Chromium 内核）并覆写 `viewport: { width: 390, height: 844 }`、`isMobile: true`、`hasTouch: true`，避免 `devices["iPhone 14"]` 触发未安装的 WebKit；
   - 失败时自动留存 `trace: "on-first-retry"` 与 `screenshot: "only-on-failure"`。
2. **认证状态复用 (`e2e/.auth/`)**：
   - 将 `e2e/.auth/`、`playwright-report/`、`test-results/` 全部加入 `.gitignore`；
   - 通过 `auth.setup.ts` 登录写入 `storageState` 供业务 E2E 复用；**若后端启用了原子 Refresh Token 轮换（`SET NX EX` 一次性消费），须按「用例 × 视口」独立签发 `e2e/.auth/<slot>.json`**，严禁不同用例或 PC/H5 共用同一份 Refresh Cookie，避免后执行用例触发 `401 TOKEN_REVOKED`。
3. **何时用 Playwright MCP 而非手写 E2E**：
   - 刚写完某个新页面、改完布局或排查前端报错时，先用 `/dev-test verify` 跑一遍 Playwright MCP 快速抓 Console + Network + 截图；
   - 确认交互定型后，再让 `test-writer` 补 1 条稳定简洁的 `e2e/*.spec.ts` 进 CI。
