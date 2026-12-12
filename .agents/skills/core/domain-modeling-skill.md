---
applicable_flavors: [uni-app, admin-naive]
---

# Domain Modeling Skill（领域建模）

> 本地化自 Matt Pocock `domain-modeling`。主动维护项目领域语言（CONTEXT.md）与架构决策记录（ADR）。

## 1. Skill 目标

在设计与开发过程中**主动**建立和锐化项目的领域模型——挑战术语、压测边界场景、把结晶的术语写进 `CONTEXT.md`、把关键架构决策写进 `docs/adr/`。这是「写」的纪律，不是「读」的惯例（任何 skill 都可以读 CONTEXT.md 查词汇；本 skill 用于**改变**模型时）。

## 2. 适用场景

- 开发涉及核心业务术语澄清（如「账户 vs 用户」、「订单 vs 单」、「X vs Y」）。
- 重构涉及领域边界、bounded context 调整。
- 复杂业务模块设计，需要统一团队语言。
- 另一个 skill（如 architecture-audit）需要维护领域模型时。

### 接入项目现状

新接入项目通常**无 CONTEXT.md / docs/adr/**，主要靠 `CLAUDE.md` + `docs/` + 模块级 `CLAUDE.md` 承载架构知识。本 skill 提供「领域语言层」的建立方法，**按需触发、不强求立即建立**——只有当术语混乱真正造成沟通成本时才落地。

## 3. 文件结构

单上下文（多数情况）：

```
/
├── CONTEXT.md              ← 领域术语表（glossary），仅术语，无实现
└── docs/adr/               ← 架构决策记录
    └── 0001-xxx.md
```

多上下文（monorepo 或多租户）：根目录 `CONTEXT-MAP.md` 指向各子上下文的 `CONTEXT.md`。若项目多产品线领域术语分化，可考虑多上下文。

**懒创建**：没有 CONTEXT.md 时，等第一个术语结晶再建；没有 docs/adr/ 时，等第一个 ADR 再建。

## 4. 会话中纪律

### 4.1 挑战术语冲突
用户用词与 CONTEXT.md 现有定义冲突时，立即指出：「CONTEXT.md 定义 'X' 为 A，但你这里似乎指 B——是哪个？」

### 4.2 锐化模糊语言
用户用模糊 / 重载词时，提议精确术语：「你说『账户』——指 Customer 还是 User？这是两个概念。」

### 4.3 具体场景压测
领域关系讨论时，用具体边界场景压测，迫使用户精确描述概念边界（如「部分退款时 Order 状态如何流转」）。

### 4.4 代码交叉验证
用户陈述「某事如何运作」时，查代码验证。矛盾时显式暴露：「代码取消整个 Order，但你说支持部分取消——哪个对？」

### 4.5 inline 更新 CONTEXT.md
术语结晶时**立即**更新 CONTEXT.md，不批量累积。

## 5. CONTEXT.md 格式

```md
# Domain Glossary

## Order
客户提交的一笔请求，含一个或多个明细行。一个 Order 对应一次确认。
- 边界：不含退款单（见 Refund）；不含未结算的草稿（见 Cart）。

## Customer
...（仅领域定义，零实现细节）
```

**CONTEXT.md 只是术语表**：不含实现细节、不做 spec、不做草稿、不记单点决策（那些进 ADR）。

## 6. ADR 规则（慎用）

**仅在三者同时成立时**才提议 ADR：

1. **难逆转**：改主意的成本显著（如换状态库、改认证模式）。
2. **无背景会困惑**：未来读者会问「为什么这么做」。
3. **真实权衡**：曾有可行替代，基于具体理由选了当前方案。

任一缺失则跳过 ADR（ephemeral 决策、自明决策、低风险决策不入）。格式：

```md
# ADR-0001: 标题
## Status: Accepted (YYYY-MM-DD)
## Context（为什么需要这个决策）
## Decision（决定了什么）
## Consequences（后果与权衡）
```

## 7. 与项目衔接

- 术语沉淀：与 `src/typings/`（技术类型契约）互补——CONTEXT.md 是业务术语，typings 是接口字段。
- 决策记录：项目 `docs/` 偏规范文档，ADR 偏单点架构决策；二者不冲突，ADR 更轻。
- 触发联动：dev-refactor、dev-development 复杂业务、`architecture-audit-skill.md`、`codebase-design-skill.md`。

## 8. 禁止事项

- 禁止把 CONTEXT.md 当 spec / 草稿 / 实现决策仓库（它只是 glossary）。
- 禁止滥用 ADR（ephemeral、自明、低风险决策不入）。
- 禁止不查代码就接受用户的领域陈述。
- 禁止批量推迟术语更新（结晶即写）。
