# 01 · Naive UI 接入与配置

> admin-naive 工程指南。按本篇搭好后，把实际值回填到 [naive-ui-skill](../skills/naive-ui-skill.md) §3。

## 1. 安装

```bash
pnpm add naive-ui @vicons/ionicons5
pnpm add -D unplugin-vue-components unplugin-auto-import
```

## 2. 按需自动导入（推荐）

```ts
// vite.config.ts
import AutoImport from 'unplugin-auto-import/vite';
import Components from 'unplugin-vue-components/vite';
import { NaiveUiResolver } from 'unplugin-vue-components/resolvers';

export default defineConfig({
  plugins: [
    AutoImport({ imports: ['vue', 'vue-router', { 'naive-ui': ['useDialog', 'useMessage', 'useNotification', 'useLoadingBar'] }] }),
    Components({ resolvers: [NaiveUiResolver() /* + 项目业务组件 resolver，如有 */] }),
  ],
});
```

- 模板直接写 `<NButton>`，不手写 import；`useMessage` 等由 auto-import 提供。
- 产物 `auto-imports.d.ts` / `components.d.ts` 不手改（见 [generated-files-rules-admin](../rules/generated-files-rules-admin.md)）。

## 3. 全局 Provider 包裹

App.vue（或根 Layout）按 `n-config-provider → n-loading-bar-provider → n-dialog-provider → n-notification-provider → n-message-provider → router-view` 嵌套。**App.vue 自身 setup 内调用 useMessage 会报错**（不在自己 Provider 内）——封装全局消息 hook（示例 `src/hooks/useMessage.ts` 导出 `useMessages()`），业务统一走它。

## 4. 主题与暗黑

```ts
// 主题 overrides 集中声明（示例 src/config/theme.ts）
export const themeOverrides = {
  common: { primaryColor: '<BRAND_COLOR>', primaryColorHover: '<BRAND_COLOR>' },
};
```

- `<n-config-provider :theme="isDark ? darkTheme : null" :theme-overrides="themeOverrides">`。
- 暗黑切换同步 `<html data-theme="dark">` + CSS 变量（若装 theme-color-system 增强，由 token 派生）。

## 5. 验收清单

- [ ] 模板组件全部免 import；`pnpm type-check` 通过。
- [ ] 任意业务页 `useMessages()` 可用（Provider 链完整）。
- [ ] 切换暗黑后 Naive 组件与全局样式同步变色。
