---
applicable_flavors: [<FRAMEWORK>, admin-naive]
---

# Codebase Design Skill（深模块设计词汇）

> 本地化自 Matt Pocock `codebase-design`。项目统一的设计词汇表，用于模块 / 接口设计。

## 1. Skill 目标

提供一套统一的设计词汇与原则，指导"设计深模块、找到正确的 seam、让代码可测可维护"。目标是 **leverage**（调用方少学多用）和 **locality**（维护者改动集中）。用这套语言替换项目中混用的 component / service / API / boundary。

## 2. 适用场景

- dev-refactor 设计阶段、模块拆分。
- `component-skill.md` 设计公共组件接口。
- 新 service / hook / store 设计。
- `architecture-audit-skill.md` 评估模块健康度。

## 3. 词汇表（用词精确，勿替换）

| 术语 | 含义 | 避免替换为 |
|------|------|-----------|
| **Module** | 有接口和实现的东西（函数 / 类 / 包 / 分层切片，尺度无关） | unit、component、service |
| **Interface** | 调用方必须知道的一切：签名 + 不变量 + 顺序约束 + 错误模式 + 配置 + 性能 | API、signature |
| **Implementation** | 模块内部代码体 | — |
| **Depth** | 接口的杠杆：每单位接口能驱动多少行为 | — |
| **Seam** | 不改原处即可改行为的位置（Michael Feathers）；接口所驻之处 | boundary（与 DDD bounded context 冲突） |
| **Adapter** | 在 seam 处满足 interface 的具体物；描述角色非内容 | — |
| **Leverage** | 调用方从 depth 获益：一份实现供 N 调用点 + M 测试复用 | — |
| **Locality** | 维护者从 depth 获益：改动 / bug / 知识 / 验证集中一处 | — |

## 4. 深 vs 浅模块

**深模块**（追求）：小接口 + 大实现。

```
┌─────────────────────┐
│   小 Interface      │  ← 方法少、参数简
├─────────────────────┤
│   深 Implementation │  ← 复杂逻辑隐藏
└─────────────────────┘
```

**浅模块**（避免）：大接口 + 小实现（几乎只转发）。

设计接口时三问：

1. 能减少方法数吗？
2. 能简化参数吗？
3. 能把更多复杂度藏进去吗？

## 5. 原则

1. **Depth 是接口属性，非实现属性**：深模块内部可由小而可测的零件组成，只是不暴露在接口上。模块可有**内部 seam**（私有，供自身测试）和**外部 seam**（接口处）。
2. **删除测试**：想象删掉这个模块——复杂度消失说明它是转发层；复杂度在 N 个调用点重现说明它有价值。
3. **接口即测试面**：调用方和测试跨同一 seam。若想"绕过接口测"，说明模块形状不对。
4. **一个 adapter 是假设的 seam，两个 adapter 才是真 seam**：没有真实变化就别引入 seam（YAGNI）。

## 6. 为可测性设计

1. **接受依赖，不创建依赖**：

   ```ts
   // 好：可测
   function processOrder(order, paymentGateway) {}

   // 差：内部 new，难测
   function processOrder(order) {
     const g = new StripeGateway();
   }
   ```

2. **返回结果，不产生副作用**：

   ```ts
   // 好
   function calculateDiscount(cart): Discount {}

   // 差
   function applyDiscount(cart): void {
     cart.total -= discount;
   }
   ```

3. **小接口面**：方法少 = 测试少；参数少 = setup 简。

## 7. 与项目衔接

- 组件设计：与 `component-skill.md` 配合，公共组件接口用深模块原则。
- Hook 设计：与 `composables-skill.md` 配合，hook 返回值即接口，追求小而深。
- 测试：与 `testing-skill.md` 配合，"接口即测试面"指导可测性。
- 术语统一：项目代码与文档统一用本表术语，避免 component / service / API / boundary 混用造成歧义。

## 8. 禁止事项

- 禁止把 depth 理解为"实现行数 / 接口行数"（会鼓励堆实现行）。
- 禁止为"可测"过度抽取纯函数（破坏 locality）。
- 禁止在只有一种实现时就引入 seam / adapter（违反 YAGNI）。
- 禁止用 component / service / API / boundary 替代本表术语。
