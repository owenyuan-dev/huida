---
name: dev-pre-development-review
description: "开发前评审命令入口（DoR）。路由到 core/pre-development-review-skill.md：PRD + 项目代码做开发前评审，产出迭代文件夹（文档AI评审/任务拆分/工时/风险/多端上架）+ 纠正回路。触发词：开发前评审、需求评审、PRD评审、开发前分析、迭代分析、技术评审。"
---

# Pre-Development Review（命令入口 · 引用 core/pre-development-review-skill）

> 薄入口：开发前评审方法论正文统一在 `.agents/skills/core/pre-development-review-skill.md`。本 adapter 提供 `/dev-pre-development-review` 命令入口与触发词路由，不重复方法论正文。
>
> 与其他 `dev-*` adapter 路由到 `.agents/workflows/*` 不同，本 adapter 路由到 `core/pre-development-review-skill.md`——因为开发前评审是通用方法论（DoR），归 core 层。首次实战 `STR-SAAS-002-v3.1.45-开发前分析`。

## 执行流程

1. 读方法论真源：`.agents/skills/core/pre-development-review-skill.md`
2. 按 8 阶段执行（研究摸底 → 差距对照 → 构思 → 计划+自查 → 分析产出 draft → 纠正回路 → 汇报 → 归档）
3. 产出迭代文件夹系列文档（00 摘要+术语表 / 01-06 + 附录）+ `_corrections.md`
4. 跑纠正回路（AI 自查 DoD + 标注人工评审点 + 修订记录）

## 定位

- **业界对标**：敏捷 DoR（Definition of Ready，开发前就绪门禁）；取舍用 MoSCoW
- **生命周期**：覆盖交付生命周期 ①评审 ②梳理分析；与 `dev-pre-test-check`（提测 gate）/ `dev-pre-release-review`（上线 gate）/ `dev-post-development-retrospective`（复盘）成闭环
- **工时方法论**：含 AI 加速系数 / 风格模版 vs variant / 四端兼容系数 / 术语表 / 聚焦端剥离

## 关联

- 方法论真源：`.agents/skills/core/pre-development-review-skill.md`
- 成对 skill：`dev-pre-test-check` / `dev-pre-release-review` / `dev-post-development-retrospective`
- 生命周期承接：`dev-delivery-lifecycle`（③UI开发 → ⑩上线）
- 路由：`skills/README.md` 路由表
