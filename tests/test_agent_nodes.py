"""T2.2 单测：LangGraph 意图路由、四类节点编排与 step_count 防死循环护栏。"""

from __future__ import annotations

from typing import Any

import pytest

from huida.agent.graph import build_agent_graph
from huida.agent.nodes import AgentDependencies
from huida.agent.router import classify_intent
from huida.config import Settings
from huida.db.repository import CandidateChunk
from huida.retrieval.engine import RetrievalDebugTrace
from huida.text2sql.executor import Text2SQLExecutor


def test_router_classifies_four_intents_accurately() -> None:
    d_rag = classify_intent("公司的信息安全规范对密级有哪些要求？")
    assert d_rag.intent == "rag_kb"

    d_sql = classify_intent("统计各渠道最近两周的销售额和订单数，用柱状图展示")
    assert d_sql.intent == "analytics_sql"

    d_order = classify_intent("查询订单 ORD-20261201-001 的详细信息")
    assert d_order.intent == "ops_mcp"
    assert d_order.order_no == "ORD-20261201-001"
    assert d_order.wants_refund is False

    d_inv = classify_intent("帮我查一下加密安全芯片还有多少库存")
    assert d_inv.intent == "ops_mcp"
    assert "加密安全芯片" in d_inv.keyword

    d_hybrid = classify_intent("查一下订单 ORD-20261205-003，对照售后退款制度判断是否可退，符合就发起退款（客户买错了）")
    assert d_hybrid.intent == "hybrid_workflow"
    assert d_hybrid.order_no == "ORD-20261205-003"
    assert d_hybrid.wants_refund is True
    assert "买错" in d_hybrid.refund_reason

    # H3 回归：只读咨询类问句绝不可误判为发起退款写操作
    d_ask1 = classify_intent("订单 ORD-20261205-003 可以退款吗？")
    assert d_ask1.wants_refund is False

    d_ask2 = classify_intent("查询订单 ORD-20261205-003 的退款进度")
    assert d_ask2.wants_refund is False
    assert d_ask2.intent == "ops_mcp"


@pytest.mark.asyncio
async def test_refund_without_order_no_prompts_instead_of_checking_inventory() -> None:
    """H3 回归：用户要求退款但未提供订单号时，明确提示补充订单号，不误调库存查询。"""
    inventory_called = False

    class _Biz:
        async def check_inventory(self, **_kwargs: Any) -> dict[str, Any]:
            nonlocal inventory_called
            inventory_called = True
            return {"items": [], "count": 0}

    graph = build_agent_graph(AgentDependencies(biz_client=_Biz()))  # type: ignore[arg-type]
    out = await graph.ainvoke(
        {
            "thread_id": "t-missing-ord",
            "query": "帮我申请退款，商品包装破损了",
            "allowed_departments": ["ops_dept"],
            "max_security_level": 2,
            "step_count": 0,
        },
        config={"configurable": {"thread_id": "t-missing-ord"}},
    )
    assert inventory_called is False
    assert out["tool_name"] == "create_refund_draft"
    assert out["tool_result"]["ok"] is False
    assert "订单号" in out["final_answer"]


@pytest.mark.asyncio
async def test_graph_runs_analytics_sql_node_with_chart_spec() -> None:
    class _Gen:
        async def generate_sql(self, _messages: list[dict[str, str]]) -> str:
            return "SELECT channel, SUM(total_amount) AS gmv FROM orders GROUP BY channel"

    class _Runner:
        async def execute_readonly(self, sql: str, *, timeout_ms: int) -> list[dict[str, Any]]:
            assert "orders.department_code IN ('ops_dept')" in sql
            return [{"channel": "wecom", "gmv": 897.0}, {"channel": "miniapp", "gmv": 504.0}]

    t2s = Text2SQLExecutor(settings=Settings(), generator=_Gen(), runner=_Runner())
    graph = build_agent_graph(AgentDependencies(text2sql_executor=t2s))

    out = await graph.ainvoke(
        {
            "thread_id": "t-sql-1",
            "query": "统计各渠道销售额并用柱状图展示",
            "allowed_departments": ["ops_dept"],
            "max_security_level": 2,
            "step_count": 0,
        },
        config={"configurable": {"thread_id": "t-sql-1"}},
    )
    assert out["intent"] == "analytics_sql"
    assert len(out["query_rows"]) == 2
    assert out["chart_spec"]["type"] == "bar"
    assert out["chart_spec"]["categories"] == ["wecom", "miniapp"]
    assert "wecom" in out["final_answer"]


@pytest.mark.asyncio
async def test_graph_runs_rag_node_with_security_level_acl() -> None:
    seen_levels: list[int] = []
    seen_depts: list[list[str]] = []

    class _FakeRetrieval:
        def retrieve(self, query: str, **kwargs: Any) -> RetrievalDebugTrace:
            seen_levels.append(int(kwargs.get("max_security_level", 0)))
            seen_depts.append(list(kwargs.get("allowed_departments") or []))
            return RetrievalDebugTrace(
                query=query,
                retrieval_mode="hybrid",
                use_rerank=True,
                bm25_backend="python_jieba",
                final_candidates=[
                    CandidateChunk(
                        chunk_id=1,
                        parent_id=1,
                        doc_id=1,
                        kb_id=1,
                        filename="售后制度V2.pdf",
                        page_no=3,
                        heading_path="退款条款",
                        content="7天内未拆封可申请无理由退货，单笔满200元需主管审批。",
                        contextual_prefix="",
                        parent_content="7天内未拆封可申请无理由退货，单笔满200元需主管审批。",
                        rerank_score=0.91,
                    )
                ],
                top_score=0.91,
                is_refused=False,
            )

    graph = build_agent_graph(AgentDependencies(retrieval_engine=_FakeRetrieval()))  # type: ignore[arg-type]
    out = await graph.ainvoke(
        {
            "thread_id": "t-rag-1",
            "query": "售后退款制度有什么规定？",
            "allowed_departments": ["public"],
            "max_security_level": 1,
            "step_count": 0,
        },
        config={"configurable": {"thread_id": "t-rag-1"}},
    )
    assert seen_levels == [1]
    assert seen_depts == [["public"]]
    assert out["intent"] == "rag_kb"
    assert len(out["rag_citations"]) == 1
    assert "售后制度V2.pdf" in out["final_answer"]
