# Wave 0 去重与切片决策（HU-01）

## 1. 指标项合并（`H-A4` + `V2.1-C4` → `HU-43`）

- `V2.1-C4`（可观测/指标）与 `H-A4`（Prometheus 最小闭环）描述同一交付面：Java Actuator/Micrometer + Python instrumentator、两端 `/metrics`、错误率/延迟/Token/拒答/限流指标、`deploy/` 抓取示例与阈值文档。
- 合并为单一任务 `HU-43`，不保留重复任务编号；Wave 4 只执行一次实现与一次验收。
- 依赖统一为 `HU-01`，避免指标实现被契约清理或 OCR 预研串行阻塞。

## 2. Stub/Live fixture 统一

- 评测用例唯一事实源：`eval/agent_eval_cases.jsonl`；`--mode mock` 与 `--mode live` 均通过 `DEFAULT_CASES_PATH` 读取同一份用例，禁止复制第二份 fixture。
- 输出按模式隔离：
  - Mock：`eval/results/agent_eval_summary.json` + `agent_eval_report.md`
  - Live：`eval/results/agent_eval_live_summary.json` + `agent_eval_live_report.md`
- 后续 `HU-30`（确定性 Stub RAG E2E）与 `HU-31`（30 题 Live）必须复用同一用例 ID/角色/期望意图，不允许用不同的题目集合制造“双份证据”。
- Wave 3 验收时以用例 ID 对齐率 100% 作为 Stub/Live 同源检查项。

## 3. Wave 0 结论

- 切片清单与依赖确认完成，`tasks.md` 为唯一进度事实源。
- 无重复建设：指标、Stub、Live 三条线均收敛到单一任务与单一 fixture。
