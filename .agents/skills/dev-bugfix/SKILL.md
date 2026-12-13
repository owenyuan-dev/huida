---
name: dev-bugfix
description: "系统化 Bug 定位、最小修复与回归验证工作流。坚持先复现、再定位根因、补回归测试、严防掩盖症状。触发词：修 bug、报错、崩溃、线上问题、异常排查、回归修复。"
metadata:
  applicable_flavors: "all"
---

# Bugfix（系统化排错与最小修复）

> 禁止凭猜测改代码。无复现或无根因证据前，不提交“碰运气修复”。

## 必读基础

- 领域基线：`.agents/skills/testing-qa/SKILL.md`、`.agents/skills/stability-security/SKILL.md`
- 历史避坑：`.agents/memory/MEMORY.md`、`.agents/memory/testing-memory.md`

## 五步排错流

1. **复现与定界**：收集报错栈、请求上下文、环境与复现步骤；优先写出一个**会稳定失败的最小复现测试**（单测或 API 集成测试）。
2. **根因定位（Root Cause）**：沿调用链与数据流向追溯真实源头，区分“根因”与“表象症状”；禁止用 `try/catch` 吞错、加无意义 `setTimeout` 或放宽类型来掩盖问题。
3. **最小安全修复**：只改与根因直接相关的代码，不顺手做无关重构；同步检查同类代码路径是否存在相同缺陷（举一反三）。
4. **回归验证**：确认原复现用例由红转绿，并跑受影响模块全量测试与类型/Lint 检查；禁止通过删弱断言让测试通过。
5. **复利沉淀**：将非平凡根因（触发条件 + 错因 + 防范要点）追加到 `.agents/memory/MEMORY.md`，并在交付中评估是否需要把教训下沉为 Lint / Hook 规则。

## 强制约束

- 禁止手改生成物（见 `.agents/project/conventions.md`）。
- 涉及认证、权限、支付、配额或数据修复的 BugFix 必须标注 **High Risk** 并附数据核对/回滚方案。
- 收尾按标准交付五项输出（Summary / Changed Files / Risks & Compatibility / Tests & Validation / Human Review Focus）。
