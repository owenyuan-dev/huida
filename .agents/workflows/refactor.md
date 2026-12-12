# `.agents/workflows/refactor.md`

# Refactor Workflow

## 1. 目标

用于结构优化、性能优化、门禁 / 流程优化、重复逻辑收敛、页面拆分、hooks / services / components 归位。优化类任务统一走本 Workflow，不新增单独 `dev-optimize`。重构和优化必须保持业务行为不变，并优先小步提交。

## 2. 适用场景

- 页面过大。
- 重复 hook / service / component。
- 跨模块引用不合理。
- 平台能力散落。
- 类型不清晰。
- 低风险技术债治理。
- 性能优化、包体优化、首屏 / 长列表优化。
- 门禁、CI、AI 流程或 `.agents` 流程优化。

### 优化任务分类

```text
结构优化：重复逻辑、文件拆分、组件 / hooks / services 归位。
性能优化：包体、首屏、长列表、图片、重复渲染；额外读取 performance-skill.md。
门禁 / 流程优化：lint、type-check、CI、AI workflow / rules / skills；额外读取 quality-gates-skill.md 或 workflow-orchestration-skill.md。
```

## 3. 标准流程

```text
确认重构目标
↓
标注当前行为
↓
识别影响范围
↓
提出最小重构方案
↓
分步执行
↓
回归验证
↓
输出残余风险
```

## 4. 规则

### 4.1 强制约束（技术栈对齐）

- 请求层统一走 <HTTP_LIB>（`<HTTP_LAYER>` + `src/api/*.ts`），状态走 `src/store/`（<STORE_LAYER>），类型手写放 `src/typings/`、生成在 `src/types/`。
- **禁止**通用 VAF 残留：`src/composables`、`src/stores`、自封装 `request.ts`、页面直写 `原生请求`。
- **不手改生成文件**：含 `src/<路由配置>`、`src/<应用配置>`、`src/pages/*/index.<project>.vue`（schema 覆盖页）、`config/registry.autogen.ts` 等，完整清单见 `.agents/rules/generated-files-rules.md`。
- 命中登录/支付/订单/钱包/优惠券/权限/全局 request/store/路由拦截/公共组件/平台 adapter/nativeBridge/`config/projects/*` 等链路时，标记 High Risk + 人工复核（见 `.agents/rules/high-risk-rules.md`）。

### 4.2 重构通用规则

- 不改变业务行为。
- 不顺手格式化无关文件。
- 不扩大范围到未确认模块。
- 公共组件、全局 store、全局 request 变更为高风险。
- 平台 adapter / nativeBridge 收敛必须说明 H5 / 小程序 / App / 鸿蒙影响。
- 性能优化必须说明基线、目标、验证方式，禁止无基准地声称提升。
- 门禁 / 流程优化必须说明是否会阻断全员开发，并给出回滚方式。
- **任务计划分档**：按 `development.md` §4.3 分档（高风险链路 / 跨模块跨端 / >3 文件必建 plan，豁免须注明原因；重构默认多文件，多数场景必建）。
- **校验分级**：改码循环内零 CLI（L0）、收尾跑增量（L1）、提测/审查/上线跑全量（L2b），权威定义见 `.agents/hooks/validation-checklist.md`「分级校验策略」。

## 5. 代码简化与去重专项

重构包含"简化"：在保持行为不变的前提下降低复杂度、消除重复。可结合 Claude Code 内置 `/simplify`、`/code-review` 使用，本节给出项目化要点。

### 简化优先级

- 消除重复逻辑：相似 hook / service / 工具函数收敛到 `src/hooks` / `src/services` / `src/utils`。
- 去除过度抽象：YAGNI，删未使用的参数、分支、中间层与预留扩展点。
- 降低单文件复杂度：过长页面 / 组件按职责拆分（参考 `component-skill.md` 归属）。
- 收敛平台分支：散落 `[平台分支]` 合并到 adapter（参考 `nativebridge-skill.md`）。

### 项目约束

- 分页 / 重复请求逻辑收敛到 `useZPaging` 与 `src/hooks`，不在页面内复制。
- 类型去重：API 与页面复用同一份 `src/typings`，禁止重复定义同结构类型。
- 简化同样不得改变业务行为、不得顺手格式化无关文件、不得扩大到未确认模块。

### 简化 Checklist

```text
[ ] 是否消除重复而非仅搬运
[ ] 是否删除未使用代码而非注释保留
[ ] 是否避免引入更大复杂度来消除小重复
[ ] 行为保持说明是否明确（见 §6 输出格式）
```

## 6. 输出格式

```md
## Refactor Goal

## Current Behavior

## Impact Scope

## Step Plan

## Changed Files

## Behavior Preservation

## Validation

## Human Review Focus
```

## 7. 按对象补充 Skill

按重构 / 优化对象补充 skill 的**权威路由**见 `.agents/skills/README.md` 路由表（含页面 / 组件 / hooks / API / store / 平台 / 性能 / 门禁 / 模块设计 / 架构体检 / 领域术语 / 构思盘问）。本 workflow **不单独维护清单副本**，以该路由表为单一事实源，避免失同步。

高风险重构（登录 / 支付 / 订单 / 钱包 / 权限 / 全局 request·store / 公共组件 / 路由拦截 / 多项目配置）额外读取 `review-skill.md` + `testing-skill.md`，见 `.agents/skills/README.md`。

## 8. Definition of Done

- 行为保持说明明确。
- 回归路径完整。
- 风险文件已标记。
- 可继续分批治理的内容已记录。
- 已使用 code-review 技能对重构变更自审，审查结论纳入 Human Review Focus。

