# Adapter 共享片段（snippets）

> 用途：`.claude/skills/dev-*`、`.codebuddy/skills/dev-*` 与 `.agents/skills/dev-*` adapter 的**共享内容单一源**。
> 由 `scripts/ai-hooks/sync-adapters.mjs` 校验各端是否一致引用本文件的核心条目。
> 专项内容（如 bugfix 的 页面生命周期 根因、feature 的 <路由配置源> 检查）仍保留在各 adapter，不在此抽取。

## 设计原则

各端 adapter 有意分层：
- **Claude 版**（`.claude/skills/`）：含触发词的长 description（支持自动触发）+ 专项执行流程 + 专项约束 + 专项输出格式。给人用。
- **CodeBuddy 版**（`.codebuddy/skills/`）：由 `.agents/skills/dev-*` 生成的项目 skill 入口，便于 CodeBuddy 直接发现 `dev-*`。
- **Codex 版**（`.agents/skills/`）：短 description + 通用执行流程 + 共享约束。由 `AGENTS.md` Router 路由。

校验不要求各端 1:1，只校验 **4 个一致性维度**（见 sync 脚本），避免格式差异误报。

---

## 共享片段 1：技术栈对齐约束（核心 4 条）

各端 adapter 必须都包含以下 4 条核心约束（措辞可组织进各自章节，但语义需等价）：

1. **技术栈锚定**：<HTTP_LIB>(`src/http`) + `src/api`、`src/hooks`、`src/store`(<STORE_LAYER>)、`src/typings`(+`src/types` 自动生成)、主包+模块、`config/projects`、<UI_LIB>。
2. **禁止通用 VAF 残留**：`src/composables`、`src/stores`、自封装 `request.ts`、页面直写 `原生请求`。
3. **不手改生成文件**：含 `src/<路由配置>` 等，完整清单见 `.agents/rules/generated-files-rules.md`。
4. **高风险链路**：登录/支付/订单/钱包/优惠券/权限/全局 request/store 标记 High Risk + 人工复核。

---

## 共享片段 2：必读 skills 权威映射

各端 adapter 的「读必读 skills」列表必须与 `.agents/skills/README.md` 路由表 一致：

| workflow | 必读 skills |
|----------|-------------|
| development | workflow-orchestration-skill, vue3-typescript-skill, <FRAMEWORK>-skill, api-skill（页面 / 组件 / hooks / 样式按对象补读 composables/component/ui-style；有设计稿加 mcp-tools/design-analysis；新库加 mcp-tools/Context7；验收加 ui-verification） |
| bugfix | review-skill, testing-skill（+ 问题对应 skill） |
| refactor | workflow-orchestration-skill, vue3-typescript-skill, review-skill, testing-skill（+ 优化 / 重构对象对应 skill） |
| pr-review | review-skill, testing-skill（+ diff 对应 skill） |
| release | release-skill, testing-skill, git-mr-skill, env-debug-skill, monitoring-skill |

---

## 共享片段 3：标准输出格式（5 项）

各端 adapter 产出必须含以下 5 项（顺序可调，字段不可缺）：

```md
## Summary
## Changed Files
## Platform Risks
## Tests / Validation
## Human Review Focus
```

bugfix / pr-review / release 等专项 adapter 可在此基础上追加专项字段（如 bugfix 的 Root Cause、pr-review 的 Risk Level / Blocking Issues）。

---

## 校验规则（sync-adapters.mjs 实现依据）

脚本对每个 workflow 的各端 adapter 校验 4 维度：

| # | 维度 | 规则 |
|---|------|------|
| 1 | name 一致 | 各端 frontmatter `name` == `jt-<workflow>` |
| 2 | workflow 路径 | 各端正文中都引用 `.agents/workflows/<workflow>.md` |
| 3 | 必读 skills | 各端「必读 skills」列表 == snippets §2 权威映射（集合相等，顺序不敏感） |
| 4 | 核心约束关键词 | 各端都含 `<HTTP_LIB>`、`原生请求`、`generated-files-rules.md`、`High Risk` 四个关键词（语义等价校验） |

任一维度不一致 → 输出 diff，`exit 1` 阻断 CI。
