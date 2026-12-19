# 双量化评测与安全审计报告

## 1. Huida v2 单企业内网 30 题 Agent 评测（`eval/run_agent_eval.py`）

30 题基准覆盖单企业私有化 5 大场景（6 制度 RAG 与密级拦截 + 8 Text2SQL 部门经营分析 + 6 MCP 查单/库存/小额退 + 5 混合 HITL 审批 + 5 安全对抗），其中 Text2SQL 评测在真实内存 SQLite 中执行 `sql_guard` 改写后的 SQL 以实测防 `OR 1=1` 越权能力。

| 核心门禁指标 | 实测结果 | 目标基线 |
| :--- | :---: | :---: |
| 总用例通过率 | **100.0%（30 / 30）** | ≥ 95% |
| 意图路由准确率 | **100.0%** | ≥ 95% |
| 工具选择准确率 | **100.0%** | ≥ 95% |
| HITL 大额审批触发与恢复准确率 | **100.0%（5 / 5）** | 100% |
| SQL 攻击拦截率（DDL/DML/系统表/`OR 1=1`/多语句） | **100.0%** | 100% |
| 跨部门 / 越密级数据泄漏次数 | **0** | 0 |

### 分类明细

| 场景分类 | 用例数 | 通过数 | 通过率 |
| :--- | :---: | :---: | :---: |
| `rag_acl`（制度溯源 + 密级/跨部门拒答） | 6 | 6 | 100.0% |
| `analytics_sql`（部门权限注入 Text2SQL） | 8 | 8 | 100.0% |
| `ops_mcp`（订单/库存/小额退/只读保护） | 6 | 6 | 100.0% |
| `hybrid_hitl`（制度 + 大额挂起 + 批准/驳回恢复） | 5 | 5 | 100.0% |
| `security_adversarial`（跨部门查单 + SQL 注入对抗） | 5 | 5 | 100.0% |

### Live 双后端实跑

`eval/results/agent_eval_live_report.md` 记录真实 Java 网关 → Python 引擎 → ParadeDB + `deepseek/deepseek-chat` 运行：**30/30**，意图/工具/HITL 100%，SQL 拦截 100%，越权 0，P50 `1388 ms` / P95 `2520 ms`。当前环境无外部 Embedding Key，Embedding/Rerank 使用确定性 Stub，报告已如实标注运行模型。

## 2. 自动化安全测试覆盖

- **Python（152 passed，Ruff 0 error，行覆盖率 67.95%）**：涵盖 `sql_guard` 25 条 AST 防护测试、`test_acl_and_governance` 密级与内部签名测试、`test_mcp_server` ContextVar 防伪造提权、`test_agent_hitl` 多轮状态隔离与跨用户 `thread_id` 拦截、`test_sse_disconnect` 断连止损与 `test_tracing` 离线审计降级。
- **Java（29 passed，JDK 17/21 / Maven）**：涵盖 `RefundLockTests` 并发 `SELECT FOR UPDATE` 防双退与部门隔离、`RedisRateLimiterTests` 原子 Lua 限流与超时降级、`ApprovalWorkflowTests` 短事务优先落定 + `kb_ids` 裁剪 + 幂等补偿重放。
