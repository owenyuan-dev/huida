---
applicable_flavors: [<FRAMEWORK>, admin-naive]
---

# Quality Gates Skill

## 1. Skill 目标

本 Skill 用于规范 AI 在质量门禁、lint、type-check、pre-commit、CI、规则收紧相关任务中的行为。目标是让规范真正进入提交和 CI，而不是停留在文档。

关联文档：

- `docs/guide/09-testing-and-ci.md`
- `docs/guide/13-quality-gates.md`
- `.agents/skills/core/testing-skill.md`

## 2. 适用场景

- 修改 ESLint / TypeScript / Husky / lint-staged。
- 新增 CI。
- 分析 lint / type-check 失败。
- 生成质量门禁改造计划。
- Review 质量配置变更。
- 建立 AI hooks 或自动检查。

### 不适用

- 测试用例编写与回归清单 → `testing-skill.md`
- 发布流程与发布检查 → `release-skill.md`
- 代码正确性评审 → `review-skill.md`

## 3. 当前项目现状

已知现状：

- `pnpm lint` 可运行全量 ESLint。
- `pnpm type-check` 可运行 `vue-tsc --noEmit`。
- commitlint 已生效。
- `lint-staged` 当前配置异常，实际未做暂存文件检查。
- `.husky/pre-commit` 当前不存在。
- CI 尚未落地。

## 4. 三层门禁模型

```text
L1 编辑器层：ESLint / Prettier 实时提示
L2 提交层：pre-commit + lint-staged
L3 CI 层：lint + type-check + build
```

规则：

- L1 提体验。
- L2 守提交。
- L3 是最终裁决。
- 本地能过不等于 CI 能过。

## 5. 渐进收紧原则

- 不一次性全开 ESLint error。
- 不一次性开启 TypeScript strict。
- 先 warn，再清理存量，再升 error。
- 每个门禁改动独立 MR。
- CI 变量和密钥不入库。

## 6. 推荐落地顺序

1. 修复 `lint-staged`。
2. 新增 `.husky/pre-commit`。
3. 修复 `prepare` 脚本并行问题。
4. ESLint 阶段 1 开 warn。
5. 建 `.gitlab-ci.yml` 跑 lint + type-check。
6. 按目录推进 TypeScript 严格度。
7. 增加 build job 和测试 job。

## 7. 输出格式

```md
## Gate Scope

## Current State

## Proposed Changes

## Risk

## Rollout Plan

## Validation Commands

## Rollback Plan
```

## 8. Review Checklist

```text
[ ] 是否会阻断全员开发
[ ] 是否分阶段启用
[ ] 是否有回滚方式
[ ] 是否保护生成文件
[ ] 是否与 CI 一致
[ ] 是否涉及 package.json / husky / tsconfig / eslint
[ ] 是否需要团队确认
```

## 9. 禁止事项

- 禁止为省事关闭已生效门禁。
- 禁止把 lint-staged 改回无效命令。
- 禁止一次性全开 strict 阻断开发。
- 禁止 CI 配置写入密钥。
- 禁止修改门禁配置不走 Review。

