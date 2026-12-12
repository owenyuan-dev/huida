# Web Platform Rules（admin-naive 专属）

> 管理后台 Web 平台红线。与 `.agents/rules/` 下通用规则（project-rules / high-risk-rules）配合。

## 单端（浏览器），无平台分支

- 本 flavor **不存在多端**，禁用条件编译与平台分支伪代码（单端 SPA 无需）。
- 不写 `// #ifdef MP-WEIXIN` 等伪条件编译，不在业务代码写 `wx.*` / `plus.*`（uni-app 专属概念）。

## 浏览器 API 隔离

- 不在业务代码（`src/views/**`、`src/components/**`）直接操作 `window` / `document` / `localStorage` / `location`。
- 统一封装到 `src/utils/web/`（如 `storage.ts` / `dom.ts` / `url.ts`），业务层调封装函数。
  - 理由：SSR 兼容（若未来上 SSR，window 在服务端不存在）、可测试、可替换。
  - 例外：仅在 `onMounted` 内且明确客户端 only 时可直用，须注释。

## SPA 路由兼容

- history 模式部署需 nginx / 服务端配置 `try_files $uri /index.html`，否则刷新 404。
- hash 模式免配置但 URL 带 `#`，按团队偏好选（接入者填，见 [vue-router-skill](../skills/vue-router-skill.md) §3）。

## SSR 占位（未来扩展）

若未来上 SSR（Nuxt / 自建）：
- `window` / `document` 访问必须在 `onMounted` 内或 `import.meta.client` 判断后。
- `localStorage` 改用 cookie / 服务端 session。
- 当前阶段：纯 SPA，上述为预留提醒。

## 浏览器兼容矩阵（接入者填）

- [ ] 目标浏览器最低版本（如 Chrome ≥ 90 / Firefox ≥ 88 / Safari ≥ 14 / Edge ≥ 90）。
- [ ] 是否需兼容 IE（一般后台不需）。

## 安全

- **XSS**：渲染用户输入用 `{{ }}`（Vue 自动转义）；禁用 `v-html` 除非确认内容已消毒。
- **CSRF**：若用 cookie 鉴权，后端校验 CSRF token；若用 Bearer token（Authorization header），天然防 CSRF。
- **接口签名**：高风险接口（如资金操作）按需加签名（接入者填机制）。
- **不内联敏感配置**：API key / 密钥走环境变量（`import.meta.env.VITE_*`），不硬编码。

## 生成文件（admin 版）

详见 `.agents/rules/generated-files-rules-admin.md`（admin 专属版）：`src/types/` 生成链路（若有）不手改；`auto-imports.d.ts` / `components.d.ts` 勿手改勿提交；dev-* adapter 由脚本生成。
