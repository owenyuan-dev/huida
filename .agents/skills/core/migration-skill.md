---
name: migration
description: 大规模迁移/依赖升级专项方法论：兼容层/灰度开关/回滚点/迁移后审计，沉淀本项目 color-token、CLS→自有埋点、git-branch-spec 等迁移经验。触发：跨版本迁移、依赖升级、迁移专项、版本大升级。
freedom: medium
---

# Migration Skill（大规模迁移 / 依赖升级专项）

## 1. Skill 目标

沉淀本项目**大规模迁移 / 依赖升级**的可复用方法论，避免每次迁移重新踩坑。覆盖：跨版本升级（uni-app / uview-plus / Vue3）、存量重构迁移（如 CLS→自有埋点）、规范统一（如 git 分支规范）、主题 token 迁移等。

与 `refactor.md` workflow 的关系：refactor 覆盖**局部重构 / 优化**（结构 / 性能 / 包体），本 Skill 覆盖**全局性、多批次、长周期、高风险**的迁移专项，强调**兼容层 / 灰度 / 回滚 / 分批次**策略。

## 2. 触发词

`跨版本迁移` / `依赖升级` / `版本大升级` / `迁移专项` / `存量改造` / `统一规范迁移`

## 3. 迁移方法论（5 步）

### 3.1 现状盘点与契约定义

- 明确**迁移前后契约**：被迁移物（模块 / 依赖 / 常量）暴露哪些接口 / 字段 / 行为，迁移后必须保持哪些不变。
- 识别**自动生成 / 禁改**对象（如 `livecore-core`、`src/types/`）：只能通过上游契约消费，不直接改。
- 建立**基线清单**：存量涉及的文件数、调用点、批次划分依据。

### 3.2 兼容层优先

- 大规模迁移优先走**兼容层 / adapter**，而非一次性全量改写：
  - 迁移埋点：`src/services/track/` 汇聚 + `IUploadAdapter` 契约，不改 `livecore-core`。
  - 迁移颜色：CSS 变量 + 组件 `v-bind(getPrimaryColor())` 兜底，`var(--color-*)` 守卫校验。
  - 迁移 git 规范：adapter / hook 统一收口，不散改。
- 兼容层设计要点：**契约不变、调用方零改动或最小改动**，否则引入的回归风险会扩散到全部调用方。

### 3.3 灰度与分批

- **分批次推进**（本项目实践）：按 主包 → 分包 → 公共组件 → 专项（Mall/Mine/JTLive）分批，每批**独立 commit**，可单独回滚。
- 每批迁移后跑 `pnpm lint` + `pnpm type-check` + 关键路径验证，**批次内不混入无关改动**。
- 高并发/长尾调用点（如埋点）用**静默 + 重试队列**降风险，失败不吞错。

### 3.4 回滚点

- 迁移前确认**回滚点**：批次粒度足够小，任何一批出问题可 revert 该批，不牵动其他批次。
- 依赖升级：lockfile 变更前记录原版本 / 原行为，必要时可 `git revert` 依赖变更。
- 明确**兜底行为**：新链路失败时的降级策略（如迁移后 401 触发登出 vs 静默）。

### 3.5 迁移后审计

- 迁移完成后做**全量审计**：检查是否还有存量残留、守卫 / 校验是否生效、契约是否漂移。
- 输出迁移报告：批次清单、变更文件、风险点、回滚记录。
- 关键决策沉淀到 `.agents/memory/`（见 `memory-skill.md`），供后续类似迁移复用。

## 4. 本项目已沉淀的迁移经验（复用参考）

| 迁移专项 | 方法要点 | memory 引用 |
|---|---|---|
| 主题 token 迁移（P0 存量颜色→语义 token，~3061 处/5 批） | dart-sass `#{}` 前置；`mix()` 规避 `color-mix()` TBS X5 盲区；`.ts` 用 `theme.primaryColor`、UnoCSS 用 `bg-[var(--color-primary)]`；守卫 `theme-variable-guard.ts` | `color-token-migration-p0.md` |
| CLS → 自有埋点接口 | `services/track/` 汇聚；`sendTrackEvents` 失败必 reject（不吞错，保重试队列）；带 `X-Token` 401 触发全局登出；字段天然对齐 DTO 无映射 | `cls-to-own-api-migration.md` |
| git 分支规范统一 | 规范统一走项目根 Git 分支规范 + adapter 收口（源项目示例） | `git-branch-spec-unification.md` |
| 多项目配置收敛 | `config/projects/*` 目录化配置源驱动 | `multi-project-config-refactor.md`、`nativebridge-stage2-isolation.md` |

## 5. 迁移 checklist

```md
## Migration Checklist
- [ ] 契约已定义（迁移前后哪些必须不变）
- [ ] 兼容层 / adapter 方案已确认
- [ ] 自动生成/禁改对象已识别（livecore-core、src/types 等）
- [ ] 分批次 + 每批独立 commit + 可回滚
- [ ] 每批过 lint + type-check + 关键路径
- [ ] 兜底 / 降级行为已明确
- [ ] 迁移后全量审计（残留 / 守卫 / 契约漂移）
- [ ] 关键决策已沉淀 .agents/memory/
```

## 6. 相关 Skill 边界

| Skill / workflow | 分工 |
|------|------|
| `refactor.md` workflow | 局部重构 / 结构 / 性能 / 包体优化 |
| 本 Skill | 全局性 / 多批次 / 长周期 / 高风险迁移专项 |
| `generated-files-rules.md` | 自动生成文件禁手改清单 |
| `memory-skill.md` | 迁移决策沉淀到 `.agents/memory/` |
| `scheduled-audit-skill.md` | 迁移后残留 / 依赖安全巡检 |
