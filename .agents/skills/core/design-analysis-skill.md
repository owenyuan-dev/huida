---
applicable_flavors: [<FRAMEWORK>, admin-naive]
---

# Design Analysis Skill

## 1. Skill 目标

本 Skill 用于把设计稿、原型、截图或 UI 描述转化为可开发、可验收的 UI 分析清单，避免页面开发时只凭印象实现。

适用项目：Vue3 + TypeScript + <FRAMEWORK> + <UI_LIB> + <CSS_SOLUTION>。

相关 Skill：

- 设计稿取稿（Pencil `.pen` / Figma）：`.agents/skills/core/mcp-tools-skill.md`
- 页面 / 模块 / 生命周期：`.agents/skills/core/<FRAMEWORK>-skill.md`
- 组件拆分：`.agents/skills/core/component-skill.md`
- 样式和主题变量：`.agents/skills/ui-style-skill.md`
- 实现后验收：`.agents/skills/core/ui-verification-skill.md`

## 2. 适用场景

- 新页面或页面改版前，有设计稿、原型、截图或明确 UI 描述。
- 新组件开发前，需要确认布局、状态和交互。
- PRD 需要补充 UI 实现范围。
- 实现前需要产出 UI 分析清单，供开发和验收对照。

### 不适用

- 样式实现写法与主题 token → `ui-style-skill.md`
- 代码实现与像素级验收 → `ui-verification-skill.md`
- 页面结构归属与模块 → `<FRAMEWORK>-skill.md`

## 3. 核心原则

1. 按从上到下、从左到右、从外到里分析。
2. 先记录页面结构，再记录元素细节。
3. 必须覆盖文字、图片、布局、层级四类重点。
4. 不凭印象合并区域，不跳过空态、加载态、错误态。
5. 不把普通 Web 设计稿假设直接套到 <FRAMEWORK>，多端风险必须标注。
6. 分析结论必须能被 `development` 和 `ui-verification` 直接消费。

## 4. 工作流程

### 4.0 取稿（Pencil / Figma）

设计稿来源与取稿统一走 `mcp-tools-skill`：

- Pencil `.pen`：`get_editor_state(include_schema: true)` → `batch_get` 读取节点（加密文件，禁 Read/Grep）。
- Figma：Figma MCP 读取节点 / 样式 token / 图切。
- 截图 / 原型：直接进入 4.1 分析。
- 取稿后按 4.1 - 4.4 分析，产出 UI 清单供 `development.md` 消费。

### 4.1 建立布局 Map

记录：

| 项目 | 要求 |
| --- | --- |
| 页面状态 | 标注默认、空态、加载、错误、弹窗、选中态等 |
| 整体尺寸 | 记录设计稿宽高、适配基准和是否为移动端 |
| 区域列表 | 按 y 轴从上到下列区域，记录名称、职责、主要元素 |
| 区域关系 | 记录上下间距、是否吸顶、是否滚动、是否固定底部 |
| 模块 / 页面归属 | 新页面必须结合 `<FRAMEWORK>-skill.md` 判断 |

### 4.2 提取区域与元素

每个区域按从外到里记录：

- 容器：宽高、padding、gap、背景、圆角、阴影、边框。
- 文字：文案、字号、字重、颜色、行高、对齐、最大行数、省略规则。
- 图片：内容来源、比例、裁剪方式、圆角、占位和加载失败兜底。
- 交互元素：按钮、tab、输入框、开关、选择器、列表项、点击区域。
- 状态：loading、skeleton、empty、error、disabled、selected、no more。

### 4.3 汇总样式规范

必须结合 `ui-style-skill.md`：

- 主题色优先映射到 `--color-primary` 等项目变量。
- 导航栏优先考虑 `<NAVBAR>`。
- 图标优先使用项目既有图标、<UI_LIB> 或 iconfont。
- 尺寸优先使用 rpx 或项目约定单位。
- 标注 safe-area、原生组件层级、H5 / 小程序 / App / 鸿蒙风险。

### 4.4 输出 UI 分析清单

输出必须包含：

```md
## UI Source

## Page / Component Scope

## Layout Map

## Region Details

## Text / Image / Icon Inventory

## Component Breakdown

## Theme Variables / Style Tokens

## States

## Interaction Notes

## Platform Risks

## Open Questions
```

## 5. 组件拆分建议

拆分判断：

- 单一区域可独立复用，进入组件。
- 单页面私有区域放页面 `components/`。
- 单模块复用放模块 `components/`。
- 跨模块稳定复用后再考虑 `src/components/`。
- 组件 API 设计必须继续读取 `component-skill.md`。

## 6. 多端风险

必须关注：

- H5：浏览器安全区、微信 JS-SDK、固定底部和滚动容器。
- 微信小程序：原生组件层级、图片域名、字体渲染差异。
- App：安全区、沉浸式导航、图片和原生插件覆盖。
- 鸿蒙：`APP-HARMONY` 适配，不假设 `APP-PLUS` 能覆盖。
- 支付宝 / 抖音：组件能力和样式隔离需专项验证。

## 7. Review Checklist

```text
[ ] 是否按从上到下、从左到右、从外到里分析
[ ] 是否记录页面 / 组件全部状态
[ ] 是否覆盖文字、图片、布局、层级
[ ] 是否标注主题变量和 hardcode 风险
[ ] 是否明确组件拆分和归属
[ ] 是否标注 safe-area、原生层级、多端风险
[ ] 是否列出待确认问题而非臆测
[ ] 是否可被 UI 验收直接使用
```

## 8. 禁止事项

- 禁止只描述视觉氛围，不落到区域、元素、状态。
- 禁止忽略空态、加载态、错误态、禁用态。
- 禁止把设计稿中的所有色值都硬编码到实现建议。
- 禁止跨模块规划组件引用。
- 禁止未确认页面归属就给出目录结论。
- 禁止把 React / Web 路由 / CSS Module 目录规范套进本项目。
