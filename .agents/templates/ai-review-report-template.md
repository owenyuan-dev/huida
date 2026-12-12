# `.agents/templates/ai-review-report-template.md`

> AI Code Review 输出模板。**先列问题，再写总结**（见 `.agents/skills/core/review-skill.md` 第 3 节）。
> 字段与 `.agents/skills/core/review-skill.md` 第 6 节、`.agents/workflows/pr-review.md` 第 10 节、`.agents/templates/pr-template.md` 对齐。
> AI Review 是第一轮扫描，**不替代人工 Review**。

---

# PR Review Result

## Risk Level

<!-- Low / Medium / High。高风险链路（登录/支付/订单/钱包/优惠券/权限/全局 request/store/路由拦截/公共组件/config/projects/生成文件）一律 High。 -->

<Risk Level>

## Impact Scope

<!-- 本次改动影响的模块、模块、链路、平台范围。 -->

<影响范围>

## Blocking Issues

<!-- 必须改才能合并。P0 会导致功能错误/安全风险/数据错误/发布事故；P1 明显回归风险/多端风险/类型/状态/生命周期问题。无则写「未发现 Blocking 问题」。 -->

### P0（Blocking）

- **[文件:行号]** <问题>
  - 原因：<>
  - 影响：<>
  - 建议：<>

### P1（Blocking）

- **[文件:行号]** <问题>
  - 原因：<>
  - 影响：<>
  - 建议：<>

## Important Suggestions

<!-- 建议改但不阻断合并。P2 可维护性/性能/重复代码/可测试性改进。 -->

### P2（Important）

- **[文件:行号]** <建议>
  - 理由：<>

## Minor Suggestions

<!-- 低风险清理项。P3 命名/文案/微小样式/低风险重构。可批量列出，无需展开原因。无则写「无」。 -->

### P3（Minor）

- **[文件:行号]** <建议>
- **[文件:行号]** <建议>

## Platform Risks

<!-- 逐平台标注风险，未涉及写「不涉及」。重点：平台分支、window/document/localStorage 隔离、原生组件层级、页面生命周期/页面生命周期、鸿蒙 APP-HARMONY、<HTTP_LIB> 缓存、<STORE_LAYER> 租户隔离。 -->

- H5：<风险或不涉及>
- 微信小程序：<风险或不涉及>
- App（Android/iOS）：<风险或不涉及>
- 鸿蒙：<风险或不涉及>
- 支付宝/抖音：<风险或不涉及>

## Missing Tests

<!-- 缺失的测试/回归说明。即使未发现问题，也要指出测试缺口，不可省略。 -->

<测试缺口>

## Suggested Patch

<!-- 可选。仅在问题明确、改动范围小、不会隐藏业务决策时给出。
     不应给 patch 的场景（见 review-skill.md §7）：支付/订单状态/钱包金额、登录权限策略、生产配置、缺少业务确认、多端行为无法本地判断。无则删除本段。 -->

```diff
<diff 或代码片段>
```

## Human Review Focus

<!-- 必须列人工复核重点。AI 无法判断的：支付金额、订单状态、权限策略、多端真机行为、生产配置。 -->

- <人工复核项 1>
- <人工复核项 2>

## Review Summary

<!-- 简短总结，写在最后。 -->

<总结>

## Merge Suggestion

<!-- Approve / Comment / Request Changes。AI 不给最终合并决定，只给建议。 -->

<Merge Suggestion>
