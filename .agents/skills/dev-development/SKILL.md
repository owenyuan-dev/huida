---
name: dev-development
description: "多技术栈通用主开发工作流，覆盖新功能、PRD、页面、接口与全栈切片开发。严格执行先读后写、契约先行、分层验证与自审闭环。触发词：新功能、PRD、新需求、新页面、新接口、开发实现。"
metadata:
  applicable_flavors: "all"
---

# Development（主开发工作流）

> 拒绝盲写。按「读事实 → 对齐方案 → 垂直切片实现 → 实跑验证 → 独立自审」推进。

## 必读基础

- 项目事实源：`.agents/project/overview.md`、`.agents/project/conventions.md`
- 领域基线：`.agents/skills/engineering-craft/SKILL.md`
- 技术栈规范：按 `AGENTS.md` 动态栈区与 `.agents/stack-profile.json` 按需读取已装 Flavor Skill（**不要加载未安装的栈文档**）
- 命中高风险链路（认证/权限/支付/配额/多租户/迁移/全局配置）必读：`.agents/skills/stability-security/SKILL.md`

## 编排边界（何时交给 dev-orchestrate）

- 本 Skill 负责**单个切片内部**怎么做完；跨会话拆分、并行派发与主控验收归 `.agents/skills/dev-orchestrate/SKILL.md`。
- 命中任一条即转编排：需求可拆 3 个以上独立切片、跨 2 个以上模块且可并行、需要独立 worktree 隔离、需要换会话或换厂商交叉评审。
- 转编排时本 Skill 作为每个 worker 的执行规范被引用，汇报模板与 DoR/DoD 门禁不在此重复定义。
- 单文件修复、强串行依赖、边界无法用一份 spec 说清的任务，留在本 Skill 内完成。

## 五阶段执行流

1. **Research（理解与探查）**
   - 核查 `.agents/memory/MEMORY.md` 相关历史踩坑与既有可复用模块。
   - 范围不明或存在多解时，切入 `dev-discover`（grill 模式）对齐关键决策；跨模块探查可委派 `code-researcher` 隔离上下文。
2. **Design & Plan（方案与切片）**
   - 明确改动文件列表、契约变更与验证层级。
   - **>3 文件 / 跨模块 / 高风险任务**必须先在 `.agents/changes/<slug>/` 落盘 `proposal.md` + `tasks.md`（推荐 `npm run ai:change:new <slug>`；高风险加 `-- --full` 生成 design 与 specs），确认后再写代码。
3. **Implement（契约先行垂直切片）**
   - 全栈改动严守顺序：`Schema 迁移 → 共享契约 → 服务端实现与集成测试 → 客户端接入 → 回归`。
   - 遵守 `engineering-craft`：显式优于隐式、三次法则防过度抽象、禁止手改生成物（见 `.agents/project/conventions.md`）。
   - 界面改动同步遵守 `design-craft`（视觉品味 + 异步四态 + 防御布局）。
4. **Verify（真实命令验证）**
   - 按 `testing-qa` 分层实跑对应测试、类型检查与 lint；交互类改动执行 `dev-test`（verify 模式）。
   - 禁止虚报未运行的命令结果。
5. **Self-Review & Handoff（自审与交付）**
   - 编码完成后执行 `dev-review`（self 模式，高危/复杂改动委派 `diff-reviewer` 独立上下文审查），`[CRITICAL]` 必须清零。
   - 沉淀非平凡踩坑到 `.agents/memory/MEMORY.md`。

## 标准交付五项（缺一不可）

1. **Summary**：变更目的与核心方案。
2. **Changed Files**：新增/修改/删除文件清单。
3. **Risks & Compatibility**：破坏性变更、回滚方式；命中高风险链路显式标注 **High Risk**。
4. **Tests & Validation**：实跑命令、测试层级（L1/L2/L3/L4）与真实结果。
5. **Human Review Focus**：需要人工重点核对的 1–3 个风险点。
