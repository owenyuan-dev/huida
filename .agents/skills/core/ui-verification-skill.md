---
applicable_flavors: [<FRAMEWORK>, admin-naive]
---

# UI Verification Skill

## 1. Skill 目标

本 Skill 用于在页面或组件实现后，对照设计稿、原型、截图或 UI 分析清单进行视觉验收，产出可修复的问题清单。

适用项目：Vue3 + TypeScript + <FRAMEWORK> + <UI_LIB> + <CSS_SOLUTION>。

相关 Skill：

- UI 分析输入：`.agents/skills/core/design-analysis-skill.md`
- 样式和多端视觉规范：`.agents/skills/ui-style-skill.md`
- 页面 / 模块 / 生命周期：`.agents/skills/core/<FRAMEWORK>-skill.md`
- 测试和回归：`.agents/skills/core/testing-skill.md`

## 2. 适用场景

- 新页面或组件实现完成后，需要检查 UI 还原度。
- BugFix 涉及布局、样式、层级、图片、文案。
- PR Review 需要判断视觉变更是否符合设计稿。
- 发布前需要补充人工视觉验收清单。

### 不适用

- 设计稿拆解与还原清单 → `design-analysis-skill.md`
- 样式写法规范与主题 token → `ui-style-skill.md`
- 功能正确性与代码评审 → `review-skill.md`

## 3. 核心原则

1. 以实际运行页面为准，不只看代码推断。
2. 按从上到下、从左到右、从外到里验收。
3. 先验 P0：布局、层级、文字、图片。
4. 再验 P1 / P2：状态、交互、主题变量、多端差异、细节样式。
5. 只记录可复现、可定位、可修复的问题。
6. 无法运行或无法截图时，必须说明验证缺口，不声称已验收通过。

## 4. 验收输入

至少需要以下一种 UI 参照：

- 设计稿链接或截图。
- 原型链接或截图。
- `design-analysis-skill.md` 产出的 UI 分析清单。
- PRD 中明确的 UI 描述。

需要确认：

- 目标页面路径或组件入口。
- 目标平台：H5、微信小程序、App、鸿蒙、支付宝、抖音。
- 页面状态：默认、空态、加载、错误、登录态、权限不足、弹窗等。
- 是否有真机或开发者工具验证要求。

## 5. 工作流程

### 5.1 打开实际页面

优先使用项目可用的运行方式：

- H5：本地 dev server + 浏览器截图。
- 小程序：开发者工具或截图。
- App / 鸿蒙：模拟器、真机或人工截图。

如果当前环境无法运行页面：

- 使用代码静态检查辅助定位风险。
- 输出 `Validation Gap`，说明未完成实际视觉验收。
- 不得写“已通过 UI 验收”。

### 5.2 对照 UI 参照

P0 必查：

| 类型 | 检查内容 |
| --- | --- |
| 布局 | 区域缺失、位置错、宽高比例错、间距错、滚动 / 固定位置错 |
| 层级 | 遮挡、z-index、原生组件覆盖、弹窗层级、吸顶 / 固底层级 |
| 文字 | 文案缺失、错字、字号、字重、颜色、行高、截断、对齐 |
| 图片 | 图片缺失、比例错、裁剪错、圆角错、占位 / 失败兜底缺失 |

P1 必查：

- loading、skeleton、empty、error、disabled、selected、no more。
- 按钮尺寸、点击区域、输入框、tab、弹窗、列表项。
- 主题变量、深浅色或多项目主题适配。
- safe-area、导航栏、固定底部。

P2 建议：

- 细微阴影、圆角、边框、动效。
- 文案换行和极端内容长度。
- 组件可复用性和样式重复。

### 5.3 产出问题清单

输出格式：

```md
## Verification Target

## Reference Source

## Environment

## P0 Issues

## P1 Issues

## P2 Suggestions

## Platform Risks

## Validation Gap

## Retest Checklist
```

问题格式：

```md
- [P0] 区域 / 元素：
  - 现象：
  - 参照：
  - 影响：
  - 建议：
```

## 6. 多端验收要求

按影响范围选择验证端：

- 普通页面样式：至少 H5 或目标小程序截图。
- 安全区 / 固定底部 / 导航栏：H5 + App 或目标小程序。
- 原生组件层级：目标小程序 / App 必验。
- 鸿蒙专项：必须标注 `APP-HARMONY`，不以 `APP-PLUS` 代替。
- 支付宝 / 抖音：发布前需专项截图或人工确认。

## 7. Review Checklist

```text
[ ] 是否实际打开目标页面或说明验证缺口
[ ] 是否有设计稿 / UI 清单 / 截图参照
[ ] 是否按从上到下、从左到右、从外到里检查
[ ] 是否覆盖布局、层级、文字、图片 P0 项
[ ] 是否覆盖 loading / empty / error / disabled 等状态
[ ] 是否标注 safe-area、原生层级、多端风险
[ ] 是否把问题写成可定位、可修复条目
[ ] 是否列出修复后的复验清单
```

## 8. 禁止事项

- 禁止只看代码就声称 UI 验收通过。
- 禁止没有参照物时主观评价“好看 / 不好看”。
- 禁止遗漏页面状态，只验默认态。
- 禁止忽略小程序、App、鸿蒙的层级和安全区差异。
- 禁止把低优先级视觉偏好写成 P0。
- 禁止在无法运行页面时隐瞒验证缺口。
