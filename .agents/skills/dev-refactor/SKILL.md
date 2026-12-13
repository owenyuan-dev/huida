---
name: dev-refactor
description: "行为不变前提下的架构重构与性能优化工作流。先锁定基线测试或性能基线，小步增量推进，严禁顺手夹带新需求。触发词：重构、解耦、降复杂度、性能优化、清理技术债、迁移改造。"
metadata:
  applicable_flavors: "all"
---

# Refactor（行为不变增量重构）

> 重构的唯一定义是：**外部可观测行为不变，内部复杂度或性能指标显著改善**。严禁边重构边塞新功能。

## 必读基础

- 领域基线：`.agents/skills/engineering-craft/SKILL.md`、`.agents/skills/testing-qa/SKILL.md`
- 性能或高风险重构额外读：`.agents/skills/stability-security/SKILL.md`（及 `references/performance.md`）

## 五步重构流

1. **锁定基线（Safety Net）**：
   - 功能重构：先确认现有自动化测试覆盖待改路径；缺测试时先补“表征测试（Characterization Tests）”锁死当前行为。
   - 性能优化：先测量并记录优化前真实基线（P95 延迟 / SQL 执行计划 / 包体 / 首字延迟），禁止盲目微优化。
2. **小步演进策略**：
   - 优先 **Expand-Contract / 绞杀者模式** 平滑替换，拒绝“推倒重写整个模块”。
   - 拆分为可独立编译、独立通过测试的小提交；每个提交只做单一结构变换。
3. **复杂度与抽象约束**：
   - 遵守 `engineering-craft` 的三次法则、删除测试与全局准入五问，不为假想未来提前抽象。
   - 禁止手改生成物（见 `.agents/project/conventions.md`）。
4. **回归与对比验证**：
   - 全量跑通受影响模块测试、类型检查与契约检查；性能优化必须给出前后对比数据。
5. **独立复核**：复杂/跨模块重构调用 `dev-review`（委派 `diff-reviewer`）核验无隐式行为漂移与爆炸半径。

## 交付要求

- 涉及数据库结构、共享契约或核心鉴权链路的重构必须标注 **High Risk** 并给出回滚路径。
- 输出标准交付五项（Summary / Changed Files / Risks & Compatibility / Tests & Validation / Human Review Focus）。
