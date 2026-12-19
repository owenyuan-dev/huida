# 编排文档约定与模板

## 1. 目录约定

```text
docs/plans/<YYYYMMDD-feature>/
├── research.md        # 搜索 worker 产出，附来源链接
├── spec.md            # 需求与验收标准（AC-1, AC-2 …）
├── plan.md            # 技术方案、模块边界、风险
├── tasks.md           # 任务表：ID / 角色 / 依赖 / 可改文件 / 证据
├── task-specs/        # 每个任务一份，直接作为 --spec-file 传入
├── reports/           # worker_done 报告留档
└── acceptance.md      # 主控验收结论：AC → 证据 → 结论
```

## 2. `tasks.md` 任务表

| ID | 角色 | 依赖 | 可改范围 | 完成证据 | 状态 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| T1 | 搜索 | — | 只读 | `research.md` | 待派发 |
| T2 | 开发 | T1 | `apps/api/src/order/**` | 测试输出 + commit | 待派发 |
| T3 | 开发 | T1 | `apps/web/src/order/**` | 测试输出 + commit | 待派发 |
| T4 | 测试 | T2, T3 | `e2e/**` | 报告 + 截图 | 待派发 |
| T5 | 评审 | T2, T3 | 只读 | `[CRITICAL]` 清零意见 | 待派发 |

## 3. 任务说明模板（`task-specs/T2-api.md`）

```markdown
# T2 实现订单查询 API

目标：按 spec.md#AC-2 提供订单查询接口。

背景/输入：
- docs/plans/<feature>/spec.md#AC-2
- docs/plans/<feature>/plan.md#接口设计

允许修改：apps/api/src/order/**、apps/api/test/order/**
禁止修改：packages/contracts/**（契约变更先 ask）

完成标准（证据）：
- `pnpm test --filter api` 通过，贴输出摘要
- 给出 curl 请求/响应示例
- 变更文件清单 + commit hash

交付物：分支 + reports/T2.md（按汇报模板）
遇到歧义：用 ask 提问，不要猜。
```

## 4. Worker 汇报模板（附在每个任务说明末尾）

```markdown
结果：成功 / 部分完成 / 失败
改动：文件列表、分支、commit
证据：命令 + 输出摘要（测试、lint、构建）
未解决：阻塞点 / 风险 / 建议
```

要求：证据必须是真实执行记录；未运行的命令不得写“通过”。

## 5. `acceptance.md` 验收表

| AC | 验收标准 | 证据 | 结论 |
| :--- | :--- | :--- | :--- |
| AC-1 | 订单可按 ID 查询 | `GET /orders/:id` 示例响应 + 单测 | 通过 |
| AC-2 | 无权限返回 403 | 集成测试输出 | 通过 |
| AC-3 | 查询 P95 < 200ms | 压测报告链接 | 不通过（缺报告） |

结论区固定四项：通过项 / 不通过项 / 返工任务 / 合并建议。

## 6. 返工记录

每次返工追加到 `reports/<task>-r<n>.md`，保留上一版报告，便于复盘定位“任务说明哪里没写清”。
