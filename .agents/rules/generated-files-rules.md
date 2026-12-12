# Generated Files Rules（通用骨架）

> 生成文件治理通用规则。**场景专属清单由所选 flavor 的同名文件补充或替换**（uni-app flavor 版同名覆盖本文件；admin flavor 见 `generated-files-rules-admin.md`）。
> 最后校准：2026-08-15

## 通用禁手改（所有项目）

- `.claude/`、`.codebuddy/`、`.trae/` 下的 dev-* adapter：由 `pnpm ai:setup-adapters` 从 `.agents/skills/dev-*` 生成，已入库，刷新用脚本、不手改。
- `src/types/`（若接入 openapi / codegen 生成链路）：改源后重跑生成命令；当前为手写类型时正常修改，如实记录现状。
- `<GEN_FILES>` — 接入者补充项目特有生成物（mock 产物 / 图标 sprite / locale 打包等），逐条写明「目标 / 应修改 / 不应修改」。

## 正确入口（通用）

| 目标 | 应修改 | 不应修改 |
| --- | --- | --- |
| AI adapter（.claude / .codebuddy / .trae） | `.agents/skills/dev-*` 源 + 重跑 `pnpm ai:setup-adapters` | adapter 生成产物直接手改 |
| 生成类型（若有） | schema / OpenAPI 源 + 生成命令 | `src/types/` 生成部分 |
| 生成配置（若有） | 对应配置源（`.config.ts` / 脚本） | 生成产物（.json 等） |

## AI 自检

涉及生成文件时，输出必须说明：

- 修改的是源配置还是生成产物。
- 是否需要重新运行开发或构建脚本刷新。
- 改动是否触及「禁手改」边界（误改生成文件需回滚 + 重跑生成命令）。
