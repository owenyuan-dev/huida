# Enhancement: `ai-safety`（AI 应用安全、Prompt 防护与成本治理）

> **可选增强包**：仅包含大模型调用（LLM Chat / RAG / Agent / 结构化生成）的 AI 应用启用；普通 CRUD 项目无需安装。

## 安装方式

```bash
node init-template.mjs /path/to/project --enhancement=ai-safety --yes
# 可与多语言/主题/SEO 增强组合启用：
node init-template.mjs /path/to/project --enhancement=i18n,theme,seo,ai-safety --yes
```

## 包含能力

1. **`ai-safety-governance` Skill**（`.agents/skills/ai-safety-governance/SKILL.md`）：
   - Prompt 注入边界隔离（系统指令与不可信用户输入/抓取文档严格分角色/标签隔离）；
   - 结构化输出 Zod 强制校验 + 解析失败降级策略（禁裸 `JSON.parse` 直接信任）；
   - 单次请求与用户日级 Token / 次数成本预算 + 用量落库 + 服务端统一网关超时与 `AbortSignal` 断连止损；
   - 日志 PII / 完整 Prompt 脱敏红线与前端 AI 生成内容来源引用/免责提示。
