# Task System Configuration（任务系统 Provider 配置）

> 本项目核心不绑定任何任务平台；按下方 `provider` 决定 `dev-task` 的执行方式。

## 当前配置

- `provider`: `none`（可选：`none` | `jira` | `github-issues` | 自定义插件名）
- `projectKey`: （接入外部任务系统后填写）
- `wipLimit`: `2`

## 状态映射（接入外部 Provider 后填写）

| 通用阶段 | Provider 状态名 |
| :--- | :--- |
| 待处理 | TODO |
| 进行中 | IN_PROGRESS |
| 阻塞 | BLOCKED |
| 提测 | IN_REVIEW |
| 完成 | DONE |

> 凭据仅从环境变量或本地忽略文件读取，严禁入库。未配置 provider 时 `dev-task` 自动降级为只读人工清单模式。
