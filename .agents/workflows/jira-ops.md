# `.agents/workflows/jira-ops.md`

# Jira 操作自动化（状态流转 / 工时 / 报告）

> **定位**：本 workflow 是 `dev-jira-task` / `dev-jira-submit-test` 两命令的正文真源（单一源），兼全局每日例程 CLI 用法手册。职责 = Jira **操作层**：领取任务切状态、每日工时、提测状态流转、自测报告、晨报/日报（全局）。需求拆分与交付编排方法论仍在 `dev-requirement-breakdown` / `dev-delivery-lifecycle`，质量 gate 仍在 `pre-test-check` 等 delivery-gate skill（边界见 §4）。
>
> 依赖：外部工具仓库 **jira-workflow**（独立 Python 仓库，零第三方依赖）提供 CLI + MCP 两种通道。成员一次性配置见其 `docs/team-setup.md`（凭据放 `~/.jira-workflow/`，不进本仓库）。
>
> 读者：前端开发、AI。命令速查见 §2，与交付流程的串接红线见 §3。

---

## 1. 通道选择：MCP 读、CLI 写

| 通道 | 工具/命令 | 用途 | 权限 |
| ---- | ---- | ---- | ---- |
| MCP（个人全局注册 `jira-workflow` server） | `mcp__jira-workflow__my_tasks` / `search` / `issue_info` / `wip_check` / `worklog_suggest` | 查任务、查详情、WIP 检查、工时补记建议 | 只读/建议 |
| MCP | `mcp__jira-workflow__log_worklog` / `add_comment` | 记工时、加评论（最小写单元） | 写，须确认后调用 |
| CLI | `start` / `transition` / `submit-test` / `create` 等 | 复合状态流转（MCP **有意不暴露**） | 写，人工确认后执行 |

**命令入口约定**（本文所有 CLI 示例统一写法）：

```bash
# 已 pip install --user -e <工具仓库> 的成员：
python -m jira_workflow <command> [args]

# 未安装的成员（JIRA_WORKFLOW 指向本机工具仓库路径，如 ~/tools/jira-workflow）：
python "$JIRA_WORKFLOW/run.py" <command> [args]
```

- **报表产物一律全局，不落业务项目**（jira 报表是全局需求，与具体项目无关）：
  - 推荐：团队/用户 config 设 `report.output_dir` 为**绝对路径**全局目录（如 `~/jira-reports/daily-reports`；绝对路径时不拼接 work root，直接生效），`daily-report` / `morning-brief` / `team-report` / `nightly-review` 四类产物均走此配置
  - 每日例程也可直接从非项目根目录执行（work root 回退工具仓库），效果相同
  - 任务级命令（`start` / `worklog` / `submit-test` / `selftest-report`）仍需在项目根执行（读项目 Git 提交、跑 lint/type-check/test），其中 `selftest-report` 的本地报告文件为**临时产物**——发布到 Jira 后即删，不入库不提交
  - MCP 调用传 `work_dir` = 项目根绝对路径（客户端 cwd 不在项目时）

---

## 2. 命令速查（按流程阶段）

| 流程阶段 | 敲 | 产出 |
| ---- | ---- | ---- |
| ② 领取任务 | `wip`（WIP 检查，处理中 ≤2）→ `start SAAS-XXXX-NN`（子任务+主任务一起切「处理中」） | 状态就位 + WIP 无告警 |
| ③ 开发每日 | `worklog <KEY> --time 2h`；或 `worklog-suggest`（缺口按当天 Git 提交占比分配，只建议不写入） | 工时真实反映进度 |
| ③ 阻塞 | `transition SAAS-XXXX --to 暂停 --comment "阻塞原因"` | 状态暂停 + 备注 |
| ④ 提测前置 | `selftest-report SAAS-XXXX --run-checks`（Jira 子任务完成度 + Git 提交 + lint/type-check/test 实测；本地报告为临时产物，发布 Jira 后即删） | 自测报告（发布到 Jira 评论） |
| ④ 提测流转 | `submit-test SAAS-XXXX --dry-run` 预演 → 确认后去掉 `--dry-run` 执行 | 自测子任务关单 + Checklist 评论 + 主任务提测说明评论 + 转「提测」+ 群通知文案 |
| ④ 仅说明 | `submit-note SAAS-XXXX --comment`（不动状态） | 提测说明评论 |
| ⑥ 修 Bug | `transition <BUG-KEY> --to 修复中` → 修完 `submit-test <BUG-KEY>` 转回「提测」 | 状态流转 + 修复说明 |
| 每日例程 | `morning-brief` + `team-report`（晨会）；`daily-report` + `worklog-suggest` + `nightly-review`（收尾） | 晨报 / 团队日报 / 夜间归档（**全局需求，无 dev-* 入口，CLI 直用**；报表跨项目汇总不落业务项目，见 §1 执行位置） |

全部 22 个命令详见工具仓库 `README.md`；所有查询命令支持 `--json` 供脚本消费。

---

## 3. 与交付流程的串接红线（顺序不可颠倒）

1. **提测四步链**（对应 `frontend-delivery-flow.md` §2④）：
   `pre-test-check` gate 判 **Go** → `git-test-reset`（reset test 分支部署）→ `submit-test --dry-run` 预演 → 正式 `submit-test`。
   gate 判 Hold/No-Go **禁止**调 `submit-test`；先 gate 后流转，质量判定与状态操作分离。
2. **编码前置**：无 Jira 子任务禁编码（`dev-delivery-lifecycle` Phase 4 门禁）；`start` 是领取任务后的第一个动作（状态先行，分支随后建 `feature/vx.y/SAAS-XXXX-NN-desc`）。
3. **工时红线**：每日更新剩余工时；`worklog-suggest` 只建议，**确认后才**逐条执行/经 `log_worklog` 写入。阻塞立即 `transition --to 暂停` + @ 相关人，不拖 deadline。
4. **提交号纪律**：commit message 任务号前置（`SAAS-XXXX-NN feat(...)`），`nightly-review` 归档与 `worklog-suggest` 分配均依赖提交号匹配。
5. **冒烟/UI（⑤）不在本 workflow**：Jira 转「提测」后，冒烟部署与设计师走查按 `frontend-delivery-flow.md` §2⑤ 执行；群通知文案由 `submit-test` 自动产出（含 @测试负责人）。

---

## 4. 边界（不与其他 dev-* 重叠）

| 场景 | 易混 | 切分 |
| ---- | ---- | ---- |
| 建 Jira 子任务 | `dev-jira-*` / `dev-requirement-breakdown` / `dev-delivery-lifecycle` | 拆分方法论与批量建单归后两者；`create` 命令仅做单条补建（0.5~8h 校验、必填预估） |
| 提测 | `pre-test-check` / `git-test-reset` / `dev-jira-*` | gate 判定 / git 操作 / Jira 状态流转，三段分离（§3.1） |
| 工时估算 | `estimation_standards` / `worklog-suggest` | 事前估算（条目级/迭代级）归 dev-* 方法论；事后补记建议归本 workflow |
| 复盘 | `dev-post-development-retrospective` / `week-report` | 归因复盘 vs 工时数据统计（后者为前者供数） |

## 5. 前提与故障

- **未注册 MCP / 未装 CLI**：读操作降级为 CLI 查询命令（`my-tasks` 等），写操作必须 CLI；两者都不可用时提示成员按工具仓库 `docs/team-setup.md` 配置，不臆造 Jira 状态。
- **凭据缺失**（`~/.jira-workflow/.env` 无 token）：命令会在 stderr 提示，不进入任何写操作。
- **状态名不匹配**（Jira 工作流调整）：`transition --list` 查可用流转后再操作。

## 6. 实战样例（SAAS-6497 全流程真机记录，2026-08-14）

```bash
# ① 拆分：开发子任务 + 自测子任务（校验前缀/0.5~8h/经办人缺省=本人）
python -m jira_workflow create --project SAAS --parent SAAS-6497 --summary "【前端】... 工作流模块" --estimate 4h   # → SAAS-6498
python -m jira_workflow create --project SAAS --parent SAAS-6497 --type 测试子任务 --summary "【前端】...自测 工作流模块" --estimate 1h  # → SAAS-6499
# ② 领取（未指派自动指派本人；start 子任务会连同主任务一起切「处理中」，无需再单独 start 主任务）
python -m jira_workflow wip && python -m jira_workflow start SAAS-6498 && python -m jira_workflow start SAAS-6499
# ③ 工时
python -m jira_workflow worklog SAAS-6498 --time 3h --comment "..."
# ④ 自测报告（含 lint/type-check/test 实测；人工补判定后 --comment 发布）
python -m jira_workflow selftest-report SAAS-6497 --run-checks
# ⑤ 提测：业务项目内先过 /dev-pre-test-check 判 Go + git-test-reset，再：
python -m jira_workflow submit-test SAAS-6497 --dry-run
python -m jira_workflow submit-test SAAS-6497 --env "..." --changes "..." --regression "..."
# 终态：SAAS-6497「提测」，SAAS-6498/6499「已完成」；群通知文案复制发群（网页端评论补 @）
```

> 图文完整版（含各步真实输出）见**工具仓库根目录** `USAGE_GUIDE.md`「一个任务的完整生命周期」（注意：非本项目的同名 `USAGE_GUIDE.md`）。
