---
applicable_flavors: [<FRAMEWORK>, admin-naive]
---

# Scheduled Audit Skill

## 1. Skill 目标

本 Skill 定义**周期性 / 手动巡检**的"巡什么、怎么触发、产出什么"。Hooks 是 AI 操作时的被动门禁，做不到定时；本 Skill 把"定期回头看"显式化：全量类型 / 规范扫描、依赖与安全、死代码、AI 度量复盘，产出可追踪的报告，而非靠记忆偶尔跑一次。

> 触发分两层：**会话内定时**（Claude Code `CronCreate` / `ScheduleWakeup`，REPL 运行时生效）与**手动巡检**（随时跑命令清单）。持久级定时兜底应走 CI，属后续可选项，**本次不落地**。

## 2. 适用场景

- 阶段性技术债扫描（冲刺末 / 月度）。
- 依赖安全与版本巡检。
- AI 使用度量复盘（`pnpm ai:metrics`）。
- 长任务开发中，会话内周期性自检 `type-check`。

### 不适用

- 编码时即时门禁 → `.agents/hooks/`（PostToolUse / Stop）。
- 当前 diff 审查 → `review-skill.md` / `pr-review.md`。
- 发布前检查与回滚 → `release-skill.md`。
- 运行时性能 → `performance-skill.md`。

## 3. 触发方式

### 3.1 会话内定时（CronCreate / ScheduleWakeup）

- **周期任务**用 `CronCreate`（recurring）：标准 5 字段 cron，本地时区。
  - 避开整点 / 半点（`:00` / `:30`），降低 fleet 同时打卡；选 `7 * * * *`、`57 8 * * *` 这类偏移分钟。
  - recurring 任务 7 天后自动过期，需向用户说明该上限。
  - 默认 `durable: false`（会话级）；仅在用户明确要求"跨会话保留"时用 `durable: true`。
- **一次性提醒**用 `CronCreate`（recurring: false）：如"N 分钟后回来跑一次 type-check"。
- 只在 REPL 空闲时触发；不要用定时任务去 poll harness 本就能通知你的后台工作。

### 3.2 手动巡检

直接跑 §4 命令清单，按 §5 模板产出报告。适合用户主动喊"巡检一下"。

### 3.3 CI（后续可选，本次不做）

持久级定时（push / schedule 触发）应落地为 `.gitlab-ci.yml`，本次范围不含；需要时按 `development.md` 高风险变更走 SDD + 人工复核。

## 4. 巡检维度与命令

> 仅列**已存在或原生支持**的命令；标注"可选引入"的需先评估再装。

| 维度 | 命令 | 说明 |
| --- | --- | --- |
| 类型检查 | `pnpm type-check` | 全量 `vue-tsc --noEmit` |
| 规范检查 | `pnpm lint` | 全量 ESLint，非 lint-staged |
| adapter 一致性 | `pnpm check:adapters` | 校验 `.agents` 路由与两端 adapter 同步 |
| AI 度量复盘 | `pnpm ai:metrics [--month=YYYY-MM]` | 读 `.agents/metrics/ai-events.log` 出月报 |
| 依赖安全 | `pnpm audit` | pnpm 原生；按高危/中危归类 |
| 依赖版本 | `pnpm outdated` | 列过期依赖，评估升级必要性 |
| 死代码 / 未使用 | _可选引入_ `knip` | 识别未引用导出、未用依赖；引入前先评估 |
| 重复代码 | _可选引入_ `jscpd` | 重复块扫描；引入前先评估 |
| 生成文件手改 | `git status --porcelain` 核对 `src/types/`、`src/<路由配置>` 等 | 编码时由 `post-edit-check.mjs` hook 自动检测；此处仅周期性核对 git 状态 |

## 5. 产出格式

```md
# 周期巡检报告（YYYY-MM-DD）

## 巡检范围
## 类型与规范（type-check / lint 摘要 + 条目数）
## 依赖与安全（audit 高危/中危、outdated 关键项）
## 死代码与重复（如执行）
## AI 度量（ai:metrics 月报要点）
## 门禁健康（adapter 一致性、生成文件手改）
## 本期 Top 风险与建议
## 下一步（建议但不自动改）
```

报告属建议性质，**不自动改代码**；高风险项（支付 / 订单 / 全局 store 等）只标注，交对应 workflow 处理。

## 6. Review Checklist

```text
[ ] 是否说明触发方式（会话内定时 / 手动 / 一次性）
[ ] 是否只跑了命令清单内或已评估的命令
[ ] 是否区分"已执行命令"与"建议方案"
[ ] 是否把可选引入项（knip/jscpd）单独标注，未擅自安装
[ ] 是否避免整点 / 半点 cron
[ ] 是否向用户说明 recurring 7 天上限（如用到 CronCreate）
[ ] 报告是否只出建议、未自动改高风险代码
[ ] 是否把高频违规反馈到 skills / workflows（参考 ai:metrics §5）
```

## 7. 禁止事项

- 禁止用定时任务 poll harness 能主动通知的后台工作（造成空转）。
- 禁止在没评估前擅自 `pnpm add` knip / jscpd 等巡检依赖。
- 禁止让巡检自动修改业务代码或全局配置。
- 禁止把 CI 作为本次产物（本次范围不含；需走 SDD）。
- 禁止用 `durable: true` 而不向用户说明持久化影响。

## 8. 关联 workflow

- 与 `quality-gates-skill.md`（lint / type-check / CI 门禁）互补：本 Skill 偏周期触发，quality-gates 偏提交与 CI 配置。
- 复盘结论回流：将 `pnpm ai:metrics` 的高频违规反馈到 `skills/` / `workflows/`，再跑 `pnpm check:adapters` 同步。
- 长任务自检可被 `development.md`（执行阶段）按需引用。
