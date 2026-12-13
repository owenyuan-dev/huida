---
name: design-craft
description: "无设计稿视觉品味（反 AI 模板脸）、物理微交互工艺、异步四态状态机与防御式 UI 布局规范。新页面设计、界面重构或 UI 走查前必读。触发词：UI 设计、视觉品味、交互体验、微交互、页面美化、异步四态、无障碍。"
metadata:
  applicable_flavors: "all"
---

# Design Craft（视觉品味与交互工艺）

> 视觉不“模板脸” + 交互像精密工具一样跟手稳固，两者缺一不可。

## 1. 写界面代码前必做：Design Read

动手前用一句话显式声明设计基调（禁止直接套默认居中 Hero + 三等宽卡片 + 紫蓝渐变）：
- **页面模式（四选一）**：`Persuade`（落地/定价页） / `Operate`（后台/工具） / `Read`（文档/协议） / `Experience`（展示/画廊）。
- **三拨盘显式赋值（1–10）**：`VARIANCE`（布局实验度）/ `MOTION`（动效强度）/ `DENSITY`（信息密度）。
  - 参考基线：管理后台 `2/2/7`（Operate），移动端竖屏 `4/3/5`，Web 落地页 `7/5/4`。

## 2. 七条不可违背的界面红线

1. **色彩与 Token 锁死**：全走项目设计 Token，严禁硬编码散色；每页锁定 **1 个主强调色（Accent）**，禁 AI 紫蓝渐变与装饰性毛玻璃；若 `.agents/stack-profile.json` 启用了 `theme` 增强或 `theme.enabled: true`，须遵守 `theme-governance` Skill（禁止散写原始黑白灰类与 `#hex`，支持浅/深/跟随系统无闪烁切换）。
2. **反三等宽卡片模板脸**：拒绝“Icon + 标题 + 描述 × 3 + 每节小标签 + 01/02/03 节号”，改用主次错位分层或信息密度驱动布局；**禁止嵌套卡片**。
3. **异步四态强制完备**：严禁只写成功态——必须显式覆盖 `Idle` / `Loading`（与终态对齐的骨架屏，>300ms 呈现防闪烁）/ `Empty`（含人话说明 + 1 个主行动按钮）/ `Error`（就地说明原因 + 一键重试 + 保留用户输入）。
4. **高频操作防呆与物理微交互**：提交瞬间锁态防重复提交；不可逆操作需二次确认或短时撤销；动效仅用 `transform / opacity`（150–300ms，进退用 Ease-Out，位移用 Ease-In-Out），尊重 `prefers-reduced-motion`。
5. **精密细节与防御布局**：同心圆角（`外圆角 ≈ 内圆角 + 内边距`）、热区 ≥ 32px（触屏 ≥ 44px）、数值统一 `tabular-nums`；表单 label 在输入框上方；用 **超长无空格 URL / 超长标题 / 0 数据 / 390px 窄屏** 4 种极端输入自检零溢出。
6. **无障碍基线**：使用语义化原生标签（`<button>` / `<a>`）、清晰 `:focus-visible`、对比度 ≥ 4.5:1、弹窗支持 `Esc` 关闭与焦点回归。
7. **多语言按需门禁（条件生效）**：若 `.agents/stack-profile.json` 启用了 `i18n` 增强或 `i18n.enabled: true`，所有可见文案、表单提示与 `aria-label` 须遵守 `i18n-governance` Skill，严禁硬编码并需双语验证零溢出。

## 3. 详细参考（按需读取）

- 无设计稿反模式红线与预检矩阵 → `references/design-taste.md`
- 异步状态机、乐观更新与微交互细则 → `references/interaction-craft.md`
