# Wave 3 审查记录（证据链与 HITL 闭环）

> 审查时间：2026-12-19
> 审查范围：HU-30 / HU-31 / HU-32 / HU-33
> 结论：**PASS（HU-33 夜间连续性待 CI 日程累积）**

## 1. 任务实现与证据

| 任务 | 实现 | 验收证据 |
| :--- | :--- | :--- |
| **HU-30** | 新增受生产门禁保护的 `stub` LLM/Embedding/Rerank；新增 `scripts/stub_rag_e2e.py`，通过真实上传 → 解析 → 分块 → 向量化 → 入库 → 检索 → ACL 过滤；CI `e2e-ci` 以 Stub 模型启动全栈并执行该脚本 | 本地实跑：4 篇制度文档全部入库，检索 top_score 0.63–0.89，L2/L3 低密级 ACL 查询 0 命中且拒答；CI 已加入同名步骤 |
| **HU-31** | 统一 Mock/Live 订单与商品夹具；修复拒答回显；补 Text2SQL 真实 category 枚举；新增部署态 SQL Guard 探针；Live 报告写入网关/Python 地址、实际模型与生成时间 | `eval/results/agent_eval_live_report.md`：**30/30**，意图 **100%**，工具 **100%**，HITL **100%**，SQL 拦截 **100%**，越权 **0**，P50 `1274ms` / P95 `2139ms` |
| **HU-32** | Python `AgentService.get_thread_status()` + `/internal/v1/agent/threads/{threadId}`；Java `GET /api/gateway/agent/threads/{threadId}` 严格校验 `u:{user}:` 归属；Vue 员工端审批后每 3 秒轮询并回显终态；新增 `scripts/hitl_initiator_e2e.py` | Java 归属测试通过；跨角色 E2E：批准 `ORD-20261208-005` 返回“审批已通过”，驳回 `ORD-20261207-004` 返回“审批已驳回” |
| **HU-33** | 新增 `.github/workflows/nightly-e2e.yml`：每日 18:00 UTC 全栈 HITL，失败仅告警；Actions Summary 输出结果；产物保留 14 天；含浏览器 HITL 回归 | 工作流 YAML 校验通过；本地等价跨角色 HITL 全链路通过；连续多日绿灯需由夜间日程累积 |

## 2. Live 评测运行上下文

- Java 网关：`http://127.0.0.1:18090`
- Python AI 引擎：`http://127.0.0.1:18000`
- LLM：真实 `deepseek/deepseek-chat`
- Embedding / Rerank：确定性 Stub（当前环境未配置外部 Embedding Key）
- 数据面：真实 ParadeDB + 真实 Java 退款/审批事务 + 真实 Python LangGraph/Checkpointer

报告已如实记录以上运行模型，未用 Mock 报告冒充 Live。

## 3. 门禁结果

| 门禁 | 结果 |
| :--- | :--- |
| `uv run ruff check src tests eval mcp_server scripts` | ✅ All checks passed |
| `uv run pytest --cov=huida --cov-fail-under=60` | ✅ 145 passed，覆盖率 67.86% |
| `mvn -f gateway-java/pom.xml test` | ✅ BUILD SUCCESS |
| `pnpm --dir web type-check` / `build` | ✅ 通过，built in 16.96s |
| Stub RAG E2E（本地实跑） | ✅ 4 文档入库，检索 + ACL 全部通过 |
| Live 30 题评测 | ✅ 30/30，SQL 拦截 100%，越权 0 |
| 跨角色 HITL（批准 + 驳回） | ✅ 员工轮询均拿到终态答复 |
| 夜间工作流 YAML | ✅ 校验通过，等待日程运行累积 |

## 4. 审查备注

- 所有 Live 用例与 Mock 用例共享 `eval/agent_eval_cases.jsonl`，订单/商品夹具已与 `agent_biz_schema.sql` 对齐。
- Live 重跑前需重置订单与审批状态；`HU-66` 将提供一键演示数据重置脚本。
- HU-33 的“连续多日夜间绿灯”属于运行期证据，代码与工作流已就位，待 CI 日程产出。
