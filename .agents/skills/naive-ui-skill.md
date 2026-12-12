---
applicable_flavors: [admin-naive]
---
# Naive UI Skill

> Vue3 管理后台的 Naive UI 组件使用规范。§3 项目占位由接入者按实际回填。

## §1 目标

统一 Naive UI 的引入方式、主题、消息 API、表单校验、表格用法，避免散乱与 Provider 缺失导致运行时报错。

## §2 适用场景

- admin-naive flavor 下的所有 `.vue` 页面 / 组件。
- 使用 `N*` 前缀 Naive UI 组件，以及项目本地封装的 `<BIZ_LIB_PREFIX>*` 业务组件。

## §3 项目占位（接入者填）

- [ ] **自动导入配置位置**：`unplugin-vue-components` + `NaiveUiResolver` 在哪个文件（示例：`vite.config.ts` 或 `unplugin-vue-resolver.js`）；`useDialog` / `useMessage` 等是否已进 `unplugin-auto-import`。
- [ ] **本地业务组件前缀与映射**（若有）：前缀（示例：`J`）、resolver 映射到哪（示例：`@/components/J*`）；是否存在外部业务组件库（示例：`@company/admin-component-lib`）及其使用边界。
- [ ] **全局消息统一封装**：项目统一消息 hook 的路径（示例：`src/hooks/useMessage.ts` 的 `useMessages()`，内部封装队列与路由切换销毁）；无封装时先建一个，业务代码不散落直接 `useMessage()`。
- [ ] 主题 overrides：主色 `<BRAND_COLOR>` 在 `NConfigProvider :theme-overrides` 的映射位置。
- [ ] 暗黑模式策略：`<html data-theme="dark">` + `theme` 切换实现位置。
- [ ] 国际化语言（zh-CN / en-US）配置位置。
- [ ] 全局 Provider 包裹位置（App.vue 或根 Layout）。

## §4 基础规则

### 引入（自动导入优先）

- 默认靠自动导入：模板直接写 `<NButton>` / `<NForm>`，**不手写** `import { NButton } from 'naive-ui'`（tree-shaking 由 resolver 保证）。
- 未配自动导入时才显式 `import { NButton } from 'naive-ui'`。
- 本地 `src/components/` 之外的公共组件，先查 resolver 映射与 `src/components/` 目录，确认存在再用；**不默认从外部业务组件库引组件**（外部库仅限既有页面沿用，新页面优先本地组件 + naive-ui）。
- 新增本地前缀组件须登记进 resolver 映射（或在使用处手动 import），否则自动导入不生效。

### Provider 包裹（★ 高频坑）

Naive 的 `useMessage` / `useNotification` / `useLoadingBar` / `useDialog` 必须在对应的 Provider 后代组件的 setup 内调用：
```vue
<!-- App.vue 或根 Layout -->
<n-config-provider :theme="theme" :theme-overrides="overrides">
  <n-loading-bar-provider>
    <n-dialog-provider>
      <n-notification-provider>
        <n-message-provider>
          <router-view />
        </n-message-provider>
      </n-notification-provider>
    </n-dialog-provider>
  </n-loading-bar-provider>
</n-config-provider>
```
```ts
// 在被 Provider 包裹的组件内
const message = useMessage();
const loadingbar = useLoadingBar();
message.success('保存成功');
```

直接在 App.vue 自身 setup 调用会报错（App 不在自己的 Provider 内）——统一封装为全局消息 hook（§3），业务代码优先用它；`window.$message` 可作兜底。

### 主题

- `NConfigProvider` 的 `:theme-overrides` 覆盖品牌色（`common.primaryColor` 等），不在组件内硬编码颜色。
- 暗黑：`:theme="darkTheme"` + 全局 `<html data-theme>` 同步 CSS 变量。
- 页面级独立主题（如暗色大屏）须局限在对应页面 hooks 内，不污染全局。
- 若装 [theme-color-system](../../../enhancements/theme-color-system/) 增强，主题走封闭色板 token，NConfigProvider overrides 由 token 派生。

### 表单校验

- `NForm` + `rules` + `ref` 调 `validate()`：
```ts
import type { FormInst, FormRules } from 'naive-ui';
const formRef = ref<FormInst>();
const rules: FormRules = { name: { required: true, message: '请输入名称' } };
async function submit() {
  try { await formRef.value?.validate(); } catch { return; /* 校验失败 */ }
  // 提交
}
```

### 表格 NDataTable（详见 admin-table-skill）

- `columns` 配置化 + `render` 函数（h / JSX）渲染自定义单元格。
- 分页受控（`:page` / `:page-count` / `@update:page`），契约见 admin-table-skill §3。

## §5 Review Checklist

- [ ] 组件是否走自动导入（未手写 `import { N* } from 'naive-ui'`）？
- [ ] 消息提示是否统一走项目消息 hook（Provider 后代内可用，未散落 `useMessage()`）？
- [ ] 是否误把外部业务组件库当默认组件源（应优先本地 `src/components/` + naive-ui）？
- [ ] 新增本地前缀组件是否已登记 resolver 映射？
- [ ] NConfigProvider 是否包裹根 router-view？主题 overrides 是否配置？
- [ ] 表单是否用 NForm rules 校验（非手写 if 判断）？
- [ ] 暗黑模式切换是否同步 NConfigProvider.theme 与全局 CSS 变量？
