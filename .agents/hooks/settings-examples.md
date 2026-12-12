# Hook 配置示例（Claude Code / Codex）

> 各 AI 工具接入 `.agents/hooks` 与 `scripts/ai-hooks` 的配置参考。
> **重要**：`.claude/` 在本项目 `.gitignore` 中（含个人权限配置），不入版本库。团队成员需手动从下方示例复制到本地 `.claude/settings.json`（与现有 `settings.local.json` 合并）。
> `.codex/hooks.json` 未被忽略，可直接提交，但 Codex 非 managed hook 需用户 trust 后才运行。

## 配套脚本

| 事件 | 脚本 |
|------|------|
| UserPromptSubmit | `node scripts/ai-hooks/scan-sensitive.mjs` |
| PostToolUse (Edit\|Write) | `node scripts/ai-hooks/post-edit-check.mjs` |
| Stop | `node scripts/ai-hooks/stop-validate.mjs` |

> PreToolUse（危险命令阻断）**第一阶段不落地**（正式决策，见 `hook-policy.md`），待第二阶段灰度验证误伤率后再启用。当前危险命令/生产地址拦截由 UserPromptSubmit 的 `scan-sensitive.mjs` 部分覆盖；完整 PreToolUse 脚本（`pre-tool-guard.mjs`）尚未实现。⚠️ **当前不要依赖 hooks 阻断 `rm -rf` / `git push --force` 等命令**，这些仍需人工把关。

---

## Claude Code（`.claude/settings.json`）

> 团队成员复制以下 `hooks` 字段，合并进本地 `.claude/settings.json` 或 `settings.local.json`。
> Claude Code 三层结构：事件 → matcher 组 → handler。`exit 2` 阻断；本配置第一阶段脚本均 `exit 0`（只提示）。

```json
{
  "hooks": {
    "UserPromptSubmit": [
      {
        "hooks": [
          {
            "type": "command",
            "command": "node scripts/ai-hooks/scan-sensitive.mjs"
          }
        ]
      }
    ],
    "PostToolUse": [
      {
        "matcher": "Edit|Write",
        "hooks": [
          {
            "type": "command",
            "command": "node scripts/ai-hooks/post-edit-check.mjs"
          }
        ]
      }
    ],
    "Stop": [
      {
        "hooks": [
          {
            "type": "command",
            "command": "node scripts/ai-hooks/stop-validate.mjs"
          }
        ]
      }
    ]
  }
}
```

参考：
- Hooks reference: https://code.claude.com/docs/en/hooks.md
- Settings 层级（Managed > Local > Project > User）: https://code.claude.com/docs/en/settings.md

---

## Codex（`.codex/hooks.json`）

> Codex matcher 字段（如 `tool_name`）随版本变化，落地时以实际 `/hooks` 命令显示的事件结构为准。非 managed command hook 需用户 review 并 trust 后运行。

```json
{
  "UserPromptSubmit": [
    {
      "hooks": [
        {
          "type": "command",
          "command": "node scripts/ai-hooks/scan-sensitive.mjs"
        }
      ]
    }
  ],
  "PostToolUse": [
    {
      "matcher": {
        "tool_name": "edit"
      },
      "hooks": [
        {
          "type": "command",
          "command": "node scripts/ai-hooks/post-edit-check.mjs"
        }
      ]
    }
  ],
  "Stop": [
    {
      "hooks": [
        {
          "type": "command",
          "command": "node scripts/ai-hooks/stop-validate.mjs"
        }
      ]
    }
  ]
}
```

落地步骤：
1. 创建 `.codex/hooks.json`（本仓库已可直接提交）。
2. 运行 `/hooks` review，确认事件结构。
3. trust 后生效。

参考：https://developers.openai.com/codex/hooks

---

## Trae

Trae 无等价 hooks 能力，靠 `.trae/rules/project_rules.md` 的「AI Hooks-like Checks」节约束。见 `.trae/rules/project_rules.md`。
