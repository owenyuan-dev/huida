---
applicable_flavors: [<FRAMEWORK>, admin-naive]
---

# Env Debug Skill

## 1. Skill 目标

本 Skill 用于规范 AI 处理环境配置、项目切换、H5 代理、小程序合法域名、App / 鸿蒙调试、本地静态资源和联调问题。

关联文档：

- `docs/guide/14-env-and-debug.md`
- `docs/guide/10-saas-config.md`
- `.agents/skills/core/api-skill.md`
- `.agents/skills/core/release-skill.md`

## 2. 适用场景

- 启动项目失败。
- 切换租户 / 项目不生效。
- H5 接口跨域。
- 小程序真机请求失败。
- App 白屏或配置未生成。
- 鸿蒙构建 / 调试问题。
- 本地静态资源服务。
- 环境变量或 API 地址排查。

### 不适用

- 代码正确性评审 → `review-skill.md`
- 多项目 / 租户配置变更 → `saas-config-skill.md`
- 发布检查与回滚 → `release-skill.md`

## 3. 配置体系

```text
env/.env
env/.env.development
env/.env.test
env/.env.production
config/projects/*.ts
env/.env.project       自动生成，不手改
```

优先级：

```text
UNI_CUSTOM_SCRIPT > VITE_APP_THEME > env/.env.project > 默认 saas
```

规则：

- 不手改 `env/.env.project`。
- 租户差异走 `config/projects/*.ts`。
- 不在业务代码硬编码环境地址。
- 生产构建必须使用 build 命令和 production mode。

## 4. 常用命令

```bash
pnpm dev:project
pnpm build:project
pnpm dev:saas
pnpm dev:saas:mp
pnpm dev:saas:app
pnpm dev:app-harmony
pnpm serve:static
pnpm kill:static
```

质量检查：

```bash
pnpm lint
pnpm type-check
```

## 5. H5 代理

H5 开发跨域使用 Vite 代理：

```text
VITE_APP_PROXY_ENABLE
VITE_APP_PROXY_PREFIX
VITE_SERVER_BASEURL
```

规则：

- 仅 H5 开发使用代理。
- 小程序 / App 走真实域名。
- 不在代理配置硬编码后端地址。

## 6. 小程序联调

检查：

- 产物目录是否正确。
- request 合法域名是否配置。
- 是否使用 https。
- 真机调试“不开启域名校验”不能遗留到提审包。
- 支付宝 / 抖音需要专项验证，不能默认复用微信判断。

常见踩坑：

- **<路由配置> 残留旧路径**（目录重命名 / 模块迁移 / 裁剪配置后）：vite-plugin-uni-pages 已在 `vite.config.ts` 配置自动清理，**重启 dev 即可**；模块裁剪由 `<路由配置源>` 的 `<MODULES>` 控制（单一事实源 `config/sub-packages.ts`）。
- **微信开发者工具文件锁**：开发者工具持有 `src` 目录句柄会导致 `git mv` 目录时 Permission denied。解决：精确 `taskkill` Tencent + mp-weixin node 进程，或逐文件 `mv` 绕过（目录句柄释放前批量 `mv` 不可行）。

## 7. App / 鸿蒙联调

App：

- `pnpm dev:saas:app` 会执行 App 配置生成。
- 检查 `src/Info.plist`、`src/androidPrivacy.json`。
- 原生插件和权限需要真机验证。

鸿蒙：

- 使用 `APP-HARMONY`。
- 不假设 `plus.*` 可用。
- 配合 DevEco Studio / HBuilderX 调试。
- 鸿蒙配置不要被 CLI 覆盖。

## 8. 输出格式

```md
## Debug Scope

## Current Environment

## Project / Platform

## Suspected Cause

## Checks

## Commands

## Resolution

## Residual Risk
```

## 9. Review Checklist

```text
[ ] 是否区分项目、环境、平台
[ ] 是否误改 env/.env.project
[ ] 是否使用正确 dev/build 命令
[ ] H5 是否误用真实跨域配置
[ ] 小程序是否合法域名
[ ] App 配置生成是否执行
[ ] 鸿蒙是否误用 APP-PLUS / plus.*
```

## 10. 禁止事项

- 禁止用默认 dev 构建发生产。
- 禁止手改 `env/.env.project`。
- 禁止在业务代码硬编码 API 地址。
- 禁止小程序提审包依赖“不校验域名”。
- 禁止忽略鸿蒙配置保护。

