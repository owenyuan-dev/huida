# Generated Files Rules（admin-naive）

> admin 后台生成文件治理。与通用骨架 `.agents/rules/generated-files-rules.md`（adapter 等通用条目）并存，本文件补充 admin 专属清单（文件名带 -admin 后缀，避免与 uni flavor 同名版在双装时冲突）。
> 接入者：§「接入者补充」按项目实际填。

## 禁止手改

以下文件含生成内容，优先通过源配置或脚本刷新：

- `.claude/`、`.codebuddy/`、`.trae/` 下的 dev-* adapter：由 `pnpm ai:setup-adapters` 从 `.agents/skills/dev-*` 生成，已入库（git 跟踪），刷新用脚本、不手改。
- `auto-imports.d.ts` / `components.d.ts`：`unplugin-auto-import` / `unplugin-vue-components` 生成的类型声明。若已被 `.gitignore` 忽略则**勿提交、勿手改**；若项目选择入库，仍不手改（改业务源码后自动刷新）。
- `src/types/`（若接入 openapi / GraphQL codegen 生成链路）：改源后重跑生成命令；**当前为手写业务类型时可正常修改**——按 `src/types/<Module>/` 模块域组织，跨模块改动需确认归属（如实记录现状，引入生成链路时更新本规则）。
- 路由自动生成部分（若用 `unplugin-vue-router`）：生成 routes 不手改，页面文件即源。

## 正确入口

| 目标 | 应修改 | 不应修改 |
| --- | --- | --- |
| AI adapter（.claude / .codebuddy） | `.agents/skills/dev-*` 源 + 重跑 `pnpm ai:setup-adapters` | adapter 生成产物直接手改 |
| 自动注册组件 | 业务组件源码 + resolver 映射 | `components.d.ts` 手改 |
| 自动导入 API | 业务源码使用处 | `auto-imports.d.ts` 手改 |
| 业务类型 | `src/types/<Module>/` 源文件 | —（无生成链路时） |
| 生成类型（若有） | OpenAPI / schema 源 + 生成命令 | `src/types/` 生成部分 |

## 接入者补充

- [ ] `<GEN_FILES>` — 项目特有的生成物（mock 产物 / 图标 sprite / locale 打包等），逐条写明「目标 / 应修改 / 不应修改」。

## AI 自检

涉及生成文件时，输出必须说明：

- 修改的是源配置还是生成产物。
- 是否需要重新运行开发或构建脚本刷新。
- 改动是否触及「禁手改」边界（误改生成文件需回滚 + 重跑生成命令）。
