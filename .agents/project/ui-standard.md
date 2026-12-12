# UI Standard

> 来源：`CLAUDE.md`、`docs/guide/02-components.md`、`docs/guide/README.md`
> 最后校准：2026-06-30

## UI 技术

- UI 组件库：<UI_LIB>。
- 样式：<CSS_SOLUTION> + CSS 变量主题。
- 主题变量由 `config/projects/*.ts` 和 Vite 注入。

## 主题配置系统

项目主题是**构建时注入**，不是运行时换肤。租户 / 项目差异应写在 `config/projects/*.ts` 的 `theme.*` 配置中，由 Vite 注入 SCSS 变量，再在 `src/style/_theme.scss` 中转为 CSS 变量供 <CSS_SOLUTION> 和组件使用。

```text
config/projects/*.ts
  ↓ Vite 注入 SCSS 变量（$theme-primary-color 等）
src/style/_theme.scss
  ↓ 定义 CSS 变量（--color-primary 等）
<CSS_SOLUTION> / Vue 组件 / SCSS 使用
```

封闭色板（34 token / 6 组，单一事实源 `src/style/_theme.scss`，色板 token 以 `src/style/_theme.scss` 为单一事实源）：

| 分组 | 变量 |
| --- | --- |
| 主色 | `--color-primary` / `-light` / `-dark` / `-disabled` / `-rgb` / `-a06` / `-a08` / `-a10` / `-a20` / `-a30` / `-a40` |
| 强调 | `--color-accent`（价格 / 重点） |
| 文字 4 档 | `--color-text-primary` / `-secondary` / `-tertiary` / `-placeholder` / `-inverse` |
| 边框 | `--color-border-light` / `-base` / `-strong` / `-darker` |
| 背景 | `--color-bg-page` / `-card` / `-mask` |
| 状态 | `--color-success` / `-warning` / `-error` / `-info` |
| 路径 | `--image-base` |

> 三层 SCSS 变量：`$theme-*`（构建期 hex，用于 `darken`/`lighten`/`mix`）→ `$ui-*`（运行时 `var()` 别名，IDE 可补全）→ `var(--color-*)`（CSS 变量）。`$ui-*` 定义见 `src/style/_tokens.scss`。dark 跟随 <UI_LIB> 双轨（`[data-up-theme='dark']` + `@media prefers-color-scheme`）。

使用方式：

```html
<view class="text-primary">主题色文字</view>
<view class="bg-card">卡片背景</view>
```

```scss
.custom-element {
  color: $ui-color-text-primary;        // SCSS 别名（IDE 可补全）
  background: var(--color-bg-card);
  border: 1px solid $ui-color-border-base;
}
```

**禁止硬编码**：新代码不得写 `#fff` / `#333` / `#666` / `#999` / `#f8f8f8` 等字面色值，必须用上述 token（存量迁移见 `.agents/plans/active/shared/color-token-migration/`）。

规则：

- 页面和组件优先使用 <CSS_SOLUTION> 主题类（如 `text-primary`、`bg-primary`）或 `var(--color-*)`。
- 不在业务代码中硬编码租户主题色；主题差异进入 `config/projects/*.ts`。
- 不假设当前支持运行时切租户或运行时换主题。
- 修改 `config/projects/*`、主题注入链路或 `src/style/_theme.scss` 时，按高风险配置变更处理并验证多端主题表现。

## 导航栏

页面导航栏必须优先使用 <UI_LIB> `<NAVBAR>`：

```vue
<<NAVBAR> title="页面标题" :placeholder="true" @leftClick="onBack" />
```

不随意自定义导航栏或引入其他第三方导航栏。

## 组件归属

| 范围 | 目录 |
| --- | --- |
| 单页面使用 | 页面 `components/` |
| 同一模块多页面使用 | `src/<MODULES>/Xxx/components/` |
| 跨模块、跨业务域复用 | `src/components/` |

只有确认跨业务复用，才提升到 `src/components/`。

## 全局组件命名

新增全局组件只使用：

- `Ui*`：基础 UI 组件，如 `UiImage`、`UiModal`、`UiEmpty`。
- `Biz*`：跨业务域复用业务组件，如 `BizUpdateModal`。

存量 `fg-*` 仅维护历史，不新增。

## 组件接口

- props / emits 必须显式类型。
- 事件表达用户意图，如 `confirm`、`select`、`close`。
- 组件不直接依赖页面路由。
- 通用组件不直接请求接口，不直接写平台 API。

## 图片和图标

- `<image>` 不使用 SVG。
- 跨端图标使用 PNG、iconfont 或组件库图标。
- 图片路径优先走项目配置或统一工具，不硬编码租户资源。

## 规则引用

- 组件归属、全局复用、类型边界见 `.agents/rules/project-rules.md`。
- 通用组件平台 API 直写风险见 `.agents/rules/platform-rules.md`。
- 公共组件高风险 Review 要求见 `.agents/rules/high-risk-rules.md`。

本文件只记录 UI 技术选型、组件命名、图片图标等细节；禁止事项以 rules 为准，避免重复维护。
