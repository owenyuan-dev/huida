# `.agents/workflows/pr-review.md`

# PR Review Workflow

## 1. Workflow 目标

本 Workflow 用于规范 Vue3 + <FRAMEWORK> + <HTTP_LIB> 项目的 Pull Request Review 流程。

目标是让 AI 在 PR 阶段帮助团队完成第一轮质量检查，提前发现明显问题，并输出统一格式的 Review 结果，提升协作效率。

---

## 2. 适用场景

当出现以下情况时，使用本 Workflow：

```text
新功能 PR
BugFix PR
重构 PR
组件 PR
接口 PR
发布前 PR
公共模块变更 PR
```

---

## 3. 输入材料

AI Review 前需要尽量提供：

```text
1. PR 标题
2. PR 描述
3. 需求背景
4. 变更文件列表
5. Diff
6. 测试结果
7. 影响平台
8. 相关 Issue / 需求链接
```

如果 PR 描述不完整，AI 必须先提示缺少哪些信息。

---

## 4. 标准流程

```text
读取 PR 背景
↓
识别变更类型
↓
识别影响范围
↓
检查 Vue 规范
↓
检查 <FRAMEWORK> 规范
↓
检查 API 和状态
↓
检查 UI 和性能
↓
检查安全和测试
↓
输出 Review
↓
标注人工重点复核区域
```

---

## 5. Step 1：识别 PR 类型

AI 需要判断 PR 类型：

```text
feature：新功能
fix：Bug 修复
refactor：重构
style：样式调整
test：测试
docs：文档
chore：工程配置
release：发布
```

同时判断风险等级：

```text
Low：纯样式、文档、小组件
Medium：普通页面、普通接口、局部逻辑
High：登录、支付、订单、权限、全局 request、全局 store、公共组件
```

---

## 6. Step 2：识别影响范围

AI 必须输出：

```text
## 影响范围

页面：
- xxx

组件：
- xxx

接口：
- xxx

<BUSINESS_DOMAINS>：
- xxx

平台：
- H5
- 微信小程序
- Android App
- iOS App

高风险链路：
- 登录 / 支付 / 订单 / 权限 / 无
```

---

## 7. Step 3：Diff Review

AI 需要按文件类型 Review。

### 7.1 `.vue` 文件

检查：

```text
Vue3 规范
TypeScript 类型
页面生命周期
组件职责
UI 状态
事件清理
样式污染
```

### 7.2 `src/api/*.ts` / `src/http/*.ts`

检查：

```text
是否通过 <HTTP_LIB>（<HTTP_LAYER>）+ src/api 统一定义
是否有参数类型
是否有响应类型
是否处理错误
是否影响登录态
```

### 7.3 `src/store/*.ts`

检查：

```text
状态是否合理
是否滥用全局 <BUSINESS_DOMAINS>
是否有类型
是否有重置逻辑
```

### 7.4 `src/utils/monitor/**` / `src/services/track/**` / `src/api/track.ts`

检查：

```text
是否区分 Aegis 与 track / eventBatch 通道
是否避免页面 / hook 中重复上报
上报失败是否静默降级且不阻塞业务
是否脱敏 token / 手机号 / 用户隐私
是否保留弱网重试或失败降级
是否说明事件名、触发时机、字段和验证方式
是否影响全局 request、登录、支付、订单等 High Risk 链路
```

### 7.5 `<路由配置源>` / `src/<路由配置>`

检查：

```text
页面路径源配置是否正确
tabBar 是否受影响
模块是否合理
导航栏配置是否正确
生成的 src/<路由配置> 是否需要同步检查
```

### 7.6 `<应用配置源>` / `src/<应用配置>`

检查：

```text
权限源配置是否变化
App 配置是否变化
小程序配置是否变化
版本信息是否变化
是否需要发布说明
生成的 src/<应用配置> 是否需要同步检查
```

---

## 8. Step 4：平台风险检查

AI 必须输出：

```text
## Platform Risks

H5：
- 是否使用浏览器专属 API

微信小程序：
- 是否有 wx.* 依赖
- 是否有审核风险
- 是否有原生组件层级风险

App：
- 是否有 plus.* 依赖
- 是否有权限变化
- 是否需要真机验证

iOS / Android：
- 是否存在平台差异
```

如果没有明显风险，也必须写：

```text
当前 diff 未发现明显平台专属风险，但仍建议在目标发布平台完成基础回归。
```

---

## 9. Step 5：测试检查

AI 必须判断是否缺少测试。

输出：

```text
## Missing Tests

建议补充：
- 单元测试：
- 组件测试：
- 页面测试：
- 平台测试：
- 回归测试：
```

高风险 PR 必须要求人工补充测试说明。

---

## 10. Step 6：Review 输出模板

AI 最终必须输出：

```text
# PR Review Result

## Review Summary

本 PR 主要变更：
风险等级：
总体结论：

## Blocking Issues

- [P0/P1] 问题描述
  - 文件：
  - 原因：
  - 建议：

## Important Suggestions

- [P2] 建议描述
  - 文件：
  - 原因：
  - 建议：

## Minor Suggestions

- [P3] 建议描述

## Platform Risks

- H5：
- 微信小程序：
- App：
- iOS / Android：

## Missing Tests

- 建议补充：

## Suggested Patch

可选代码建议。

## Human Review Focus

请人工重点复核：

## Merge Suggestion

Approve / Comment / Request Changes（详见 §11）。AI 不给最终合并决定，只给建议。
```

---

## 11. Approve / Request Changes 建议

AI 不直接决定是否合并，但可以给出建议：

```text
Approve 建议：
没有 Blocking 问题，风险较低，测试说明完整。

Comment 建议：
没有严重问题，但存在可优化点。

Request Changes 建议：
存在 P0/P1 问题，或核心链路缺少测试，或平台风险未验证。
```

输出示例：

```text
建议状态：Request Changes

原因：
当前 PR 涉及订单支付状态变更，但未看到支付失败、取消支付、支付成功后二次确认的测试说明，建议补充后再合并。
```

---

## 12. PR 作者自检模板

PR 作者提交前应填写：

```md
## 背景

## 改动内容

## 影响范围

## 测试情况

- [ ] H5
- [ ] 微信小程序
- [ ] Android App
- [ ] iOS App

## 风险点

## 回滚方案

## AI 使用说明

- 是否使用 AI：
- 使用场景：
- 是否人工确认：
```

---

## 13. 高风险 PR 规则

以下 PR 自动视为 High Risk：

```text
修改 <HTTP_LAYER> 或 src/api/*
修改登录逻辑
修改 token 逻辑
修改权限逻辑
修改支付逻辑
修改订单状态
修改钱包 / 余额 / 优惠券
修改公共组件
修改全局 <BUSINESS_DOMAINS>
修改 <应用配置源> 权限或生成的 src/<应用配置>
修改发布配置
```

High Risk PR 必须满足：

```text
1. 有完整 PR 描述。
2. 有明确测试说明。
3. 有人工 Review。
4. 有回滚方案。
5. 不能仅凭 AI Review 合并。
```

---

## 14. 禁止事项

AI 在 PR Review 中不允许：

```text
1. 未看 diff 就总结。
2. 没有依据地要求大重构。
3. 忽略 <路由配置源> / <应用配置源> 及生成文件同步关系。
4. 忽略平台差异。
5. 忽略测试缺失。
6. 直接说“可以合并”而不说明风险。
7. 替代人工最终决策。
8. 对不确定内容给出确定判断。
```

---

## 15. Definition of Review Done

一次 AI PR Review 完成必须包含：

```text
[ ] Review Summary
[ ] 风险等级
[ ] 影响范围
[ ] Blocking Issues
[ ] Important Suggestions
[ ] Platform Risks
[ ] Missing Tests
[ ] Human Review Focus
[ ] 合并建议
```
