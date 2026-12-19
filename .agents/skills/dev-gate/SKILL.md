---
name: dev-gate
description: "研发全生命周期四阶段质量门禁：dor（开发前技术评审）、dod（提测前准入）、release（上线前 Go/Hold/No-Go）、retro（迭代无指责复盘）。触发词：开发前评审、DoR、提测检查、DoD、上线前检查、迭代复盘。"
metadata:
  applicable_flavors: "all"
---

# Gate（研发全生命周期质量门禁）

> 用统一门禁取代零散口头把关，按所处阶段选择对应模式并给出明确准入判定。

## 模式路由

| 模式 | 对应阶段 | 判定输出 | 详细清单 |
| :--- | :--- | :--- | :--- |
| `dor` | 开发前技术评审（DoR） | Ready / Blocked | `references/gate-checklists.md` §1 |
| `dod` | 提测前准入检查（DoD） | Go / No-Go | `references/gate-checklists.md` §2 |
| `release` | 上线前发布评审 | Go / Hold / No-Go | `references/gate-checklists.md` §3 |
| `retro` | 迭代无指责复盘 | 根因 + 门禁下沉项 | `references/gate-checklists.md` §4 |

## 通用纪律

1. **证据优先**：每一条通过项必须附带真实文件、命令输出或测试记录，禁止口头“应该没问题”。
2. **一票否决项**：存在未清零 `[CRITICAL]`、明文密钥风险、未豁免破坏性迁移、或高风险链路无回滚预案时，直接判 **No-Go / Blocked**。
3. **复利闭环**：`retro` 产出的高频同类故障，必须明确“写入 `.agents/memory/`”还是“下沉为自动化 Hook/Lint/单测规则”，避免下次重犯。
4. **变更单可验证**：`dod` / `release` 前运行 `npm run ai:change:validate --all`；归档前确认任务全部勾选，再运行 `npm run ai:change:archive <slug>`。
