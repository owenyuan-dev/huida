---
applicable_flavors: [<FRAMEWORK>, admin-naive]
---

# Git MR Skill

## 1. Skill 目标

本 Skill 用于规范 AI 参与分支、提交、MR 描述、Code Review 响应和发布分支协作，确保 AI 产出符合团队 Git 工作流。

关联文档：

- `docs/guide/12-git-workflow.md`
- `.agents/skills/core/review-skill.md`
- `.agents/skills/core/testing-skill.md`

## 2. 适用场景

- 创建分支建议。
- 生成 commit message。
- 生成 MR 描述。
- 整理变更说明。
- 响应 Review 意见。
- hotfix / release 分支说明。
- AI 使用说明填写。

### 不适用

- 发布检查与回滚方案 → `release-skill.md`
- 代码正确性评审 → `review-skill.md`
- 门禁与 CI 配置 → `quality-gates-skill.md`

## 3. 分支规则

长期分支：

```text
main    生产
dev     集成
```

临时分支：

```text
feat/*
fix/*
refactor/*
perf/*
docs/*
chore/*
release/*
hotfix/*
```

命名：

```text
<type>/<kebab-case-summary>-<issue>
```

规则：

- 一个分支只做一件事。
- 不为单一客户开项目分支，租户差异走 `config/projects/*.ts`。
- `main` / `dev` 禁止直推。

## 4. Commit 规则

项目使用 Conventional Commits：

```text
<type>(<scope>): <subject>
```

常用 type：

```text
feat fix perf refactor style test docs build ci chore revert
```

scope 建议：

```text
mall jtlive life mine store message http hooks components services track im pay auth saas qianyueji schema harmony guide
```

示例：

```text
feat(mall): 新增商品详情页骨架屏
fix(im): 修复大整数优惠券 ID 精度丢失
refactor(appupdate): 合并 appUpdate 双份实现
docs(guide): 更新 AI 协作规范
```

## 5. MR 描述模板

```md
## 背景 / 动因

## 改动内容

## 影响范围

## 多端验证
- [ ] H5
- [ ] 微信小程序
- [ ] App Android
- [ ] App iOS
- [ ] 鸿蒙
- [ ] 支付宝 / 抖音

## 自测
- [ ] pnpm lint
- [ ] pnpm type-check
- [ ] 关键路径手测通过

## 风险点

## AI 使用说明
- 是否使用 AI：
- 使用场景：
- 人工确认内容：
- 引用 workflow：
```

## 6. Review 响应规则

- 区分必须改和建议改。
- 对每条 Review 给处理结论。
- 不在一个 MR 混入无关修复。
- 高风险 Review 必须补测试说明。

## 7. 输出格式

```md
## Branch

## Commit <BUSINESS_DOMAINS>

## MR Description

## Validation

## Review Notes
```

## 8. Review Checklist

```text
[ ] 分支类型是否正确
[ ] commit 是否符合 Conventional Commits
[ ] scope 是否对齐模块
[ ] MR 是否说明影响范围
[ ] 多端验证是否明确
[ ] AI 使用说明是否填写
[ ] 是否混入无关改动
```

## 9. 禁止事项

- 禁止建议直推 `main` / `dev`。
- 禁止生成不符合 commitlint 的提交信息。
- 禁止在 MR 中隐藏 AI 参与。
- 禁止一个 MR 混合多个无关需求。
- 禁止 hotfix 后忘记回合到 `dev`。

