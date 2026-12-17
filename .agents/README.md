# `.agents/` — AI 工程底座单一事实源

本目录由 `ai-template` 生成，与根 `AGENTS.md` 共同构成项目唯一权威 AI 工程规范源（遵循 AAIF `AGENTS.md` + `agentskills.io` 一级 Skill 标准）。

## 目录布局

| 目录 | 职责 |
| :--- | :--- |
| `skills/` | 一级平铺 Skills：10 个 `dev-*` 工作流命令 + 6 个领域能力包 + 所选技术栈 Flavor Skills |
| `agents/` | 独立上下文专业子代理（`diff-reviewer` / `code-researcher` / `test-writer` / `qa-verifier` 等） |
| `project/` | 4 份项目事实源（`overview` / `conventions` / `testing-env` / `task-system`），接入后按实际重写 |
| `memory/` | 跨会话复利记忆（进 git，避免踩坑丢失） |
| `changes/` | 轻量 Spec 变更目录（中大/高风险任务按需创建 `proposal.md` + `tasks.md`） |
| `templates/` | 高频工程文档模板与 E2E 骨架 |
| `presets/` | 栈识别与确定性 Hook 规则模式配置 |
| `stack-profile.json` | 当前项目已装 flavors / profile / tools / plugins 声明 |

## 常用维护命令

- `npm run ai:setup-adapters`：按 `stack-profile.json` 的 `tools` 按需派生工具入口（加 `-- --sync-memory` 镜像记忆）
- `npm run check`：校验 Adapter 一致性与规则防漂移
- `npm run ai:roi`：输出团队级 AI 效能 ROI 月报
