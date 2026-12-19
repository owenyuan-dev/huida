# Wave 2 审查记录（真流式与路由能力）

> 审查时间：2026-12-19
> 审查范围：HU-20 / HU-21
> 结论：**PASS**，满足 G2 退出门禁

## 1. 任务实现与证据

| 任务 | 实现 | 验收证据 |
| :--- | :--- | :--- |
| **HU-20** | `LLMProvider.async_stream_chat()` 基于 `AsyncOpenAI` 逐 Token 流式；`AgentDependencies.synthesize_stream_fn` 注入生产 LLM；`synthesize_node` 通过 LangGraph `get_stream_writer()` 实时推送 token；`AgentService` 改用 `stream_mode=["updates","custom"]`；断连时逐 Token 检查并 `aclosing` 取消上游；离线模板保持单行兜底，不再 48 字符切分 | `test_agent_streaming.py` 验证 token delta 顺序、`done.token_stream=true`、断连后最多 1 个 delta 且无 done；`test_sse_disconnect.py` 原回归继续通过 |
| **HU-21** | 规则未命中（`ambiguous=True`）时才调用轻量 LLM 路由；路由 JSON 严格解析并回落确定性规则；新增 `resolved_query` 贯穿 RAG/Text2SQL/MCP；`history_summary` 滚动追加并按 1200 字符上限截断，同时注入路由与合成提示词 | `test_ambiguous_query_uses_llm_route_and_resolves_coreference` 验证指代解析后订单工具命中；`test_multi_turn_summary_is_bounded_and_reaches_llm_router` 验证摘要入路由且不超上限；解析器非法输出回落测试 |

## 2. 关键设计

- 确定性快路径不变：`classify_intent()` 规则命中时完全不调用 LLM。
- 真流式与离线兜底解耦：生产走 AsyncOpenAI Token 流；无 Key/异常时回落 `_default_synthesize_answer()`，且仅按行补齐。
- 审批终态不走 LLM，保持确定性“批准/驳回 + 状态恢复”文案，避免模型改写业务结论。
- 多轮历史只保存“用户问题 + 助手答复摘要”，不保存完整对话，字符上限硬约束。

## 3. 门禁结果

| 门禁 | 结果 |
| :--- | :--- |
| `uv run ruff check src tests eval mcp_server` | ✅ All checks passed |
| `uv run pytest --cov=huida --cov-fail-under=60` | ✅ 140 passed，覆盖率 67.43% |
| `uv run python eval/run_agent_eval.py --mode mock` | ✅ 30/30 passed，SQL 拦截 100%，ACL 泄漏 0 |
| 既有 Agent/HITL/SSE/API/Eval 回归 | ✅ 17 passed |
| 新增流式/路由测试 | ✅ 7 passed |

## 4. 审查备注

- 本 Wave 仅改动 Python Agent/Provider/Lifespan，未触碰 Java、Web 与部署文件；Wave 1 的 Maven/Web 门禁仍有效。
- 真实模型 Live 评测依赖模型 Key，安排在 Wave 3 `HU-31` 执行。
- `AsyncOpenAI` 连接池在 lifespan 关闭阶段释放，避免常驻连接泄漏。
