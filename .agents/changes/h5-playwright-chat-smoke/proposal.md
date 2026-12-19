# Huida 问答链路 Playwright 冒烟（Proposal）

> 变更标识：`h5-playwright-chat-smoke`
> 状态：`READY FOR REVIEW`
> 创建时间：2026-12-18
> 风险等级：低（E2E）
> 关联计划：`gongzuo/04-project-portfolios/2026-12-18-huida-monoops-fix-plan.md`（H5.2）

## 1. 方案

- 抽出 `e2e/login.ts` 复用登录流程。
- 新增 `e2e/chat.spec.ts`：
  - admin 登录 → 进入问答；
  - 输入问题 → 点击“发送提问”；
  - 断言“引用来源：”与“复制”按钮出现。
- 使用 Docker Chromium 实跑，避免本机浏览器依赖。

## 2. 验收

- 3 条 E2E（admin 菜单 / staff 菜单 / admin 问答）全部通过。
