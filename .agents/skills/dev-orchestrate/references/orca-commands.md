# 编排环境映射与命令速查

> 本文只服务 `dev-orchestrate`。命令以当前运行的 Orca 版本为准，版本差异用 `<CLI> --help` 校正。

## 1. 环境映射（示例，按实际机器替换）

| 抽象角色 | 个人环境 | 公司环境 | 说明 |
| :--- | :--- | :--- | :--- |
| 主控 | 强推理长上下文 agent | 强推理主力模型 | 不写业务代码 |
| 搜索 | 联网 + 文档检索 MCP | 同左 | 只读 |
| 核心开发 | 主力模型 | 高配模型 | 独立 worktree |
| 普通开发 | 经济档模型 | 常规模型 | 按 spec 执行 |
| 测试 | 经济档 + 浏览器自动化 MCP | 独立测试会话 | 独立 worktree |
| 评审 | 经济档初审，主力终审 | 独立评审会话 | 只看 spec + diff |

> 映射表放仓库外的个人配置或 `SOUL.md`，不要写进共享 Skill，避免跨环境漂移。

## 2. 解析 CLI

- 会话内若已注入 `ORCA_CLI_COMMAND`，直接使用该值
- Linux 上在 Orca 托管终端之外，使用 `orca-ide`；**禁止裸跑 `orca`**，它会命中 GNOME 读屏器
- 每次会话只解析一次，后续命令复用同一可执行文件

## 3. 命令速查

| 需求 | 命令 | 关键点 |
| :--- | :--- | :--- |
| 建协作 | `run-create --environment local --objective "<目标>"` | 一个功能对应一个 Run |
| 建任务 | `task-create --spec-file <f> --task-title <t> --deps '["<id>"]'` | 多行内容必须用 `--spec-file`，不用 heredoc |
| 查可执行 | `task-list --environment local --ready --brief` | 每次被唤醒先跑一次 |
| 启 worker | `worker-start --task <id> --agent <a> --worktree new-child --name <短名>` | 改代码必须 `new-child` |
| 发消息 | `send --to dispatch:<id> --subject ".." --body ".."` | 已结束的 worker 会把消息当追加任务 |
| 回提问 | `reply --id <msg>` | 能从任务说明推出答案就直接回 |
| 人工决策 | `gate-create --task <id> --question .. --options '[..]'` | 架构选型、破坏性变更、合并前 |
| 看输出 | `worker-read --dispatch <id>` | 不要读 worker 终端 |
| 看板 | `worktree ps` / `worktree set --comment "…"` | comment 当状态栏 |
| 历史 | `search` | 复盘与检索既有会话 |

## 4. 完整示例

```bash
<CLI> orchestration run-create --environment local --objective "订单查询功能"

# 调研（只读，可共享当前目录）
<CLI> orchestration task-create --environment local --task-title "调研" \
  --spec-file docs/plans/20261215-order/task-specs/T1-research.md

# 开发（依赖调研）
<CLI> orchestration task-create --environment local --task-title "API" \
  --spec-file docs/plans/20261215-order/task-specs/T2-api.md --deps '["<T1>"]'
<CLI> orchestration task-create --environment local --task-title "前端" \
  --spec-file docs/plans/20261215-order/task-specs/T3-web.md --deps '["<T1>"]'

# 测试（依赖两个开发任务）
<CLI> orchestration task-create --environment local --task-title "E2E" \
  --spec-file docs/plans/20261215-order/task-specs/T4-e2e.md --deps '["<T2>","<T3>"]'

<CLI> orchestration task-list --environment local --ready --brief
<CLI> orchestration worker-start --environment local --task <T1> --agent <search-agent> --worktree current
# T1 完成被唤醒后：
<CLI> orchestration worker-start --environment local --task <T2> --agent <dev-agent> --worktree new-child --name order-api
<CLI> orchestration worker-start --environment local --task <T3> --agent <dev-agent> --worktree new-child --name order-web
# → 结束本回合，等唤醒
```

## 5. 低阶终端绑定（需要指定非默认 profile 时）

```bash
<CLI> terminal create --worktree <wt> --title "<任务>" --command "<agent> -p <profile>" --json
<CLI> terminal wait --terminal <handle> --for tui-idle --timeout-ms 60000 --json
<CLI> orchestration worker-start --task <task_id> --terminal <handle> --json
```

## 6. 限制与坑位

| 坑 | 后果 | 规避 |
| :--- | :--- | :--- |
| 任务说明缺范围 | worker 越界改共享契约 | 写明允许/禁止路径，越界先 `ask` |
| 盲信 `worker_done` | 失败任务被当成完成 | 核对测试输出与 commit |
| 裸跑 `orca` | 触发读屏器 | 用 `orca-ide` 或 `ORCA_CLI_COMMAND` |
| 中途打断非支持型 agent | 消息排队到回合结束 | 拆细任务或改用支持打断的 agent |

并发上限、worktree 隔离与依赖绑定红线见 `SKILL.md` §6。

## 7. 定时与复盘（可选）

- 回归与依赖巡检：编排器的定时任务能力，夜间跑，早间看报告
- 复盘：用会话历史检索定位“哪类任务返工最多”，再反哺任务说明模板
