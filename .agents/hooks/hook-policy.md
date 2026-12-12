# Hook Policy（分阶段启用策略）

> 规定团队 Hooks 的启用节奏、阻断边界、环境约束与临时禁用方式。

## 核心原则

1. **先提示后阻断**：第一阶段所有规范类检查只输出 warning（`exit 0`），不阻断开发。
2. **只阻断危险操作**：危险命令、敏感信息、生产配置修改可立即阻断（`exit 2`）。
3. **Hook 不改业务代码**：只检测、提示、阻断；不自动 `eslint --fix`，不自动重构。
4. **Hook 是安全网的最后一道，不是唯一一道**：必须配合 `pnpm lint`、`pnpm type-check`、CI、人工 Review。
5. **SDD 闭环只提示不替做**：Hook 检测高风险变更是否缺少 change-id/proposal/tasks，只提示，不自动创建或归档。

## 分阶段策略

### 第一阶段（当前）：只提示

```text
✅ 启用（warning，exit 0）
- 扫 原生请求 直调
- 扫 window/document/localStorage 未隔离
- 扫 any/as any 滥用
- 扫新页面未配 <路由配置源>
- 扫生成文件被手改（完整清单见 `.agents/rules/generated-files-rules.md`）
- 扫高风险文件未标 High Risk
- Stop 缺少 Summary/Tests/Platform Risks/Human Review Focus

⛔ 阻断（exit 2）
- rm -rf 根目录
- git push --force / git reset --hard
- npm/pnpm/yarn publish
- 涉及 .env.production 的写入
- prompt 含密钥/token/私钥/生产地址/未脱敏隐私
```

### 第二阶段（后续）：阻断高风险

- 扩大阻断到生成文件手改、高风险文件无说明修改。
- 需团队灰度验证误伤率后启用。

### 第三阶段（后续）：接入质量检查

- PostToolUse 接入 `pnpm lint`、`pnpm type-check`（增量）。
- 视情况接入单元测试。

### 第四阶段（后续）：度量

- 统计：AI 改动文件数、AI Review 问题数、高风险变更数、Hook 拦截次数、重复问题趋势。
- 归属 T10 度量任务。

## 环境约束

### Windows / PowerShell

- 脚本使用 Node.js ESM（`.mjs`），不依赖 bash 专属语法。
- 调用 `git` 时用 `execSync` 并 `try/catch`，失败返回空数组（不抛错阻断流程）。
- 路径使用 `path` 模块拼接，避免硬编码 `/` 或 `\`。
- stdin 读取用 `process.stdin`，兼容被管道或直接调用。

### 跨工具差异

- Claude Code：matcher 支持 `"Edit|Write"` 正则；`exit 2` 阻断；`PreToolUse` 可用 `hookSpecificOutput.permissionDecision:"deny"`。
- Codex：matcher 字段（如 `tool_name`）随版本变化，以实际 `/hooks` 显示为准；非 managed hook 需用户 trust 后才运行。
- Trae：无等价 hooks，靠 `.trae/rules/project_rules.md` 的「AI Hooks-like Checks」节约束。

## 临时禁用

- 提示型 hook 命中后不影响流程，无需禁用。
- 如需临时绕过阻断型 hook（如合法的 `git push --force`）：在 commit message 或 prompt 中说明理由，并由人工执行该操作（不让 AI 绕过）。
- 团队可在 `.claude/settings.local.json`（已 gitignore）覆盖项目配置以本地禁用，不影响团队默认策略。

## 不做事项

- 不在第一阶段启用会频繁误伤的强阻断。
- 不让 hook 访问生产密钥或生产接口。
- 不让 hook 自动修改、提交、发布业务代码。
- 不把 hook 作为唯一安全检查。
- 不让 hook 自动创建或归档 SDD change。
