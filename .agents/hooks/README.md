# AI Hooks（Vue3 + `<FRAMEWORK>` + `<HTTP_LIB>` 自动门禁）

> 本目录定义团队 AI Coding 工具（Claude Code / Codex / Trae）的 Hooks 规则。
> Hooks 把 `.agents/rules`、`.agents/skills`、`.agents/workflows` 从「建议」升级为「自动门禁」。

## 关系定位

```text
Rules / Skills / Workflows   → 告诉 AI 应该怎么做
Hooks                        → 强制检查 AI 有没有做到
CI / Human Review            → PR 与发布阶段的统一兜底
```

Hooks **不替代** CI、测试和人工 Review，只在 AI 工作过程中即时提醒与阻断。

## 五层 Hook 模型

| 层 | 事件 | 时机 | 职责 | 默认行为 |
|----|------|------|------|----------|
| 1 | UserPromptSubmit | 用户提交 prompt 后、AI 处理前 | 扫描敏感信息、提示缺失上下文 | 命中密钥/生产地址则阻断 |
| 2 | PreToolUse | AI 调用工具前 | 阻断危险命令、高风险写入 | ⚠️ **第一阶段未落地**；当前由 `scan-sensitive.mjs`（UserPromptSubmit）部分覆盖危险命令/生产地址；完整 PreToolUse 脚本待第二阶段 |
| 3 | PostToolUse | 文件编辑后 | 扫描原生请求直调、浏览器 API、`any`、生成文件、路由配置风险 | **第一阶段只 warning** |
| 4 | Stop | 任务结束前 | 检查 Summary/Changed Files/Platform Risks/Tests/Human Review Focus | **第一阶段只 warning** |
| 5 | High Risk | 命中高风险文件 | 强制标记 High Risk、提示人工复核、提示 SDD 闭环 | **第一阶段只 warning** |

## 文件职责

| 文件 | 职责 |
|------|------|
| `README.md`（本文件） | Hooks 总览、五层模型、文件索引 |
| `hook-policy.md` | 分阶段启用策略、Windows/PowerShell 约束、临时禁用开关 |
| `high-risk-files.md` | 高风险文件清单（单一源引用 `.agents/rules/high-risk-rules.md`，补充本项目实际路径） |
| `validation-checklist.md` | Stop 阶段必检项 + code-review 自审检查 + SDD 闭环检查清单 |

## 脚本与配置

- 可执行脚本：`scripts/ai-hooks/*.mjs`（ESM，与项目 `type:module` 一致）
- Claude Code 配置：`.claude/settings.json`
- Codex 配置示例：`.codex/hooks.json`
- Trae：不具备等价 hooks 能力，靠 `.trae/rules/` 注入

## 参考资料

- Claude Code Hooks：https://code.claude.com/docs/en/hooks.md
- Codex Hooks：https://developers.openai.com/codex/hooks
