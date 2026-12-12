# Release Standard

> 来源：`CLAUDE.md`、`docs/guide/10-saas-config.md`、`docs/guide/12-git-workflow.md`、`docs/guide/14-env-and-debug.md`
> 最后校准：2026-06-30

## 多项目构建

本项目是构建时多项目，不是运行时动态租户。

当前项目配置（目录化，每项目 `index.ts` + `app.ts` + `assets/` + `schemas/`）：

- `config/projects/saas/`（<PROJECT_NAMES>，默认 green）
- `config/projects/<PROJECT_NAMES>/`（<PROJECT_NAMES>，blue）

项目解析优先级：

```text
UNI_CUSTOM_SCRIPT
> VITE_APP_THEME
> env/.env.project
> 默认 saas
```

## 开发和构建入口

推荐：

- `pnpm dev:project`
- `pnpm build:project`

常用快捷：

- `pnpm dev:saas`
- `pnpm dev:saas:mp`
- `pnpm dev:saas:app`
- `pnpm build:saas`（H5，已含 `--mode production`）
- `pnpm build:saas:mp`
- `pnpm build:saas:app`

## 生成配置

| 目标 | 源头 | 生成产物 |
| --- | --- | --- |
| 页面、模块、tabBar | `<路由配置源>`、`src/tabbar/config.ts` | `src/<路由配置>` |
| App manifest | `<应用配置源>`、`config/projects/*` | `src/<应用配置>` |
| 项目环境缓存 | 项目选择脚本 | `env/.env.project` |
| iOS/Android 预处理 | `scripts/generate-info-plist.ts`、`scripts/generate-android-privacy.ts` | `src/Info.plist`、`src/androidPrivacy.json` |

生成产物禁止手改。

## 发布协作

- `main`：生产。
- `dev`：集成。
- 日常分支：`feat/*`、`fix/*`、`refactor/*`、`docs/*`、`chore/*`。
- 发布分支：`release/*`。
- 紧急修复：`hotfix/*`。

提交信息遵循 Conventional Commits。

## 发布前验证

至少说明：

- `pnpm lint`
- `pnpm type-check`
- 目标项目和环境。
- 目标平台。
- 多端验证矩阵。
- 回滚方案。

## 高风险发布项

- `config/projects/*`
- `<应用配置源>`
- `<路由配置源>`
- 环境变量。
- 发布脚本、构建脚本。
- App 权限、包名、版本号、SDK 配置。
- 小程序 AppID（微信/支付宝/抖音）、支付配置、合法域名。

## 规则引用

- 生成产物修改边界见 `.agents/rules/generated-files-rules.md`。
- 发布、配置、AppID、支付配置、App 权限等高风险项见 `.agents/rules/high-risk-rules.md`。
- 多端发布验证风险见 `.agents/rules/platform-rules.md`。

本文件只记录发布事实、命令入口和配置优先级；禁止事项以 rules 为准，避免重复维护。
