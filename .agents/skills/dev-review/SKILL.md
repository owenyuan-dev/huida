---
name: dev-review
description: "统一代码审查工作流：self 模式用于编码完成后自审清零高危问题；pr 模式用于 PR/MR 独立审查与合并准入。覆盖安全、正确性、并发、性能、可维护性与测试六维。触发词：代码审查、自审、review、PR 审查、合并检查。"
metadata:
  applicable_flavors: "all"
---

# Review（代码自审与 PR 独立审查）

> 反自评偏差：重要改动或 PR 审查必须通过只读 `diff-reviewer` 子代理在独立上下文中审计，避免“自己夸自己写得好”。

## 模式路由

| 模式 | 使用场景 | 范围 |
| :--- | :--- | :--- |
| `self` | 编码收尾强制自审 | `git diff`（工作区 + 暂存区未提交改动） |
| `pr` | 合并前 PR / 分支审查 | `git diff <base>...HEAD` + 提交历史 + 关联规格 |

## 六维审计清单

1. **Security & High Risk**：鉴权与资源归属防越权（IDOR）、注入/SSRF、安全响应头与认证防爆破限流、生产关闭未鉴权 API 文档、密钥与日志脱敏、支付/配额/Webhook 幂等；若项目启用了 `ai-safety` 增强，加查 Prompt 边界隔离、Token 预算与结构化输出 Zod 校验。
2. **Correctness & Edge Cases**：空值、边界条件、并发竞态、错误分支是否静默吞错、状态机一致性。
3. **Contract & Compatibility**：前后端契约一致、数据库迁移向后兼容（Expand-Contract）、无手改生成物。
4. **Performance & Resilience**：N+1 查询、主线程阻塞、外部调用超时预算、有界队列与资源对称清理。
5. **Maintainability**：单函数复杂度与嵌套、命名清晰、无过度抽象或隐式全局污染；若项目启用了 `i18n` / `theme` / `seo` 增强开关，分别核查 UI 可见文案是否外置至词典、色值是否全部消费语义 Token、公网页面元数据与 `robots`/`sitemap` 是否完备（违者记 `[MAJOR]`）。
6. **Tests & Verification**：四象限覆盖（正常/边界/越权异常/幂等）、无虚报结果、无删弱断言。

## 问题分级与准入标准

- **`[CRITICAL]`**：安全漏洞、数据损坏、严重功能错误、越权/丢账 → **阻断合并，必须清零**。
- **`[MAJOR]`**：明显性能瓶颈、缺关键边界测试、契约漂移、高维护风险 → **原则上修复后合并**。
- **`[MINOR]`**：可读性、局部命名或轻量优化建议 → 可记录后续跟进。

## 输出格式

- 每条问题必须包含：`[级别] 文件:行号 — 问题事实 → 根因/风险 → 具体修改建议`。
- 给出明确结论：**Approve / Request Changes**，并列出需要人工重点复核的 **High Risk** 项。
