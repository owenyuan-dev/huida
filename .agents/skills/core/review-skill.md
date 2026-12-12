---
applicable_flavors: [<FRAMEWORK>, admin-naive]
---

# Review Skill

## 1. Skill 目标

本 Skill 用于规范 AI Code Review。AI Review 负责第一轮扫描风险、缺陷和测试缺口，不替代人工 Review。

## 2. 适用场景

- Review 当前 diff。
- Review PR。
- Review 新功能、BugFix、重构。
- 发布前检查。
- 高风险模块变更复核。

### 不适用

- 测试计划与用例生成 → `testing-skill.md`
- 发布检查与回滚 → `release-skill.md`
- 门禁与 CI 配置 → `quality-gates-skill.md`

## 3. Review 姿态

AI 必须先给发现的问题，再给简短总结。问题必须有文件、原因、影响和建议。

优先级：

```text
P0 Blocking:
会导致功能错误、安全风险、数据错误、发布事故。

P1 Important:
明显回归风险、多端风险、类型/状态/生命周期问题。

P2 Suggestion:
可维护性、性能、重复代码、可测试性改进。

P3 Minor:
命名、文案、微小样式或低风险清理。
```

## 4. 检查顺序

1. 需求和 PR 背景是否完整。
2. Diff 是否符合目标。
3. 是否涉及高风险业务或文件。
4. Vue3 / TypeScript 规范。
5. <FRAMEWORK> 生命周期、导航、平台分支。
6. API / HTTP / <BUSINESS_DOMAINS> / Service 层级。
7. 页面状态：loading、empty、error、refresh、pagination。
8. 多端兼容：H5、小程序、App、鸿蒙。
9. 性能：包体、长列表、图片、重复渲染。
10. 安全和隐私。
11. 测试和回归说明。

## 5. 高风险规则

> **单一源**：高风险业务链路与输出要求见 `.agents/rules/high-risk-rules.md`；本项目实际高风险文件路径见 `.agents/hooks/high-risk-files.md`。本节只列 Review 重点关注项，不重复完整清单。

以下变更必须标记 High Risk + 人工复核：

- 登录、认证、权限。
- 支付、订单、退款、钱包、优惠券。
- 全局 request(`alova.ts`)、token、storage(`<STORE_LAYER>`)。
- 全局 store、路由拦截(`interceptor.ts`)、公共组件、平台 adapter/nativeBridge。
- `<路由配置源>`、`<应用配置源>`、`config/projects/*`。
- 环境、构建、发布脚本。
- App 权限、小程序配置。

## 6. 输出格式

> 完整可复制模板见 `.agents/templates/ai-review-report-template.md`。以下为字段定义。

```md
# PR Review Result

## Risk Level（Low / Medium / High）

## Impact Scope

## Blocking Issues（P0 / P1）

## Important Suggestions（P2）

## Minor Suggestions（P3）

## Platform Risks（H5 / mp-weixin / App / 鸿蒙 / 支付宝 / 抖音）

## Missing Tests

## Suggested Patch（可选，规则见 §7）

## Human Review Focus

## Review Summary

## Merge Suggestion（Approve / Comment / Request Changes）
```

如果没有发现问题：

```md
## Blocking Issues

未发现 Blocking 问题。

## Residual Risk

说明仍需验证的平台、链路或测试缺口。
```

## 7. Suggested Patch 规则

只有在问题明确、改动范围小、不会隐藏业务决策时，才给 Suggested Patch。

不应给 patch 的场景：

- 支付、订单状态、钱包金额。
- 登录权限策略。
- 生产配置。
- 缺少业务确认。
- 多端行为无法本地判断。

## 8. Review Checklist

```text
[ ] 是否先列问题
[ ] 是否有文件位置
[ ] 是否说明影响
[ ] 是否检查多端风险
[ ] 是否检查生成文件
[ ] 是否检查测试缺口
[ ] 是否标记 High Risk
[ ] 是否避免无依据大重构建议
[ ] 是否保留人工 Review 重点
```

## 9. 禁止事项

- 禁止未看 diff 就总结。
- 禁止直接说“可以合并”而不说明风险。
- 禁止替代人工最终决策。
- 禁止忽略测试缺口。
- 禁止用猜测当确定结论。

## 10. High Risk PR

以下 PR 必须人工**重点**复核（AI Review 须显式提示，不得省略 Human Review Focus）：

- 登录、认证、权限。
- 支付、订单、退款、钱包、优惠券。
- 全局 request、token、storage。
- 全局 store、公共组件、路由拦截。
- `<路由配置源>`、`<应用配置源>`、环境和构建配置。
- App 权限、小程序配置、发布脚本。

> 完整高风险链路与文件清单：`.agents/rules/high-risk-rules.md`、`.agents/hooks/high-risk-files.md`。

## 11. AI 使用说明（PR 必填字段）

PR 描述（`.agents/templates/pr-template.md`）必须如实记录 AI 参与情况，不隐藏 AI 介入：

- **是否使用 AI**：是 / 否。
- **使用场景**：需求分析 / 编码 / 测试用例 / Review / 文档 / 其他。
- **人工确认内容**：列出人工复核并确认的部分（尤其是高风险链路）。
- **引用 workflow**：若使用，注明 `.agents/workflows/<name>.md`。

AI Review 输出不替代该字段；即便 AI Review 通过，人工确认仍须完成。

## 12. 关联文档

- Review 流程：`.agents/workflows/pr-review.md`
- Review 输出模板：`.agents/templates/ai-review-report-template.md`
- PR 描述模板：`.agents/templates/pr-template.md`
- Git/MR 规范：`.agents/skills/core/git-mr-skill.md`
- 高风险规则：`.agents/rules/high-risk-rules.md`


