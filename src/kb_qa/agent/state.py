"""LangGraph 一体化企业 Agent 状态定义（Week 3 手写编排）。"""

from __future__ import annotations

from typing import Annotated, Any, Literal, TypedDict

from langchain_core.messages import BaseMessage
from langgraph.graph.message import add_messages


class AgentState(TypedDict, total=False):
    """统一承载知识库 RAG、Text2SQL 报表查询、MCP 业务操作与人工审批状态。"""

    messages: Annotated[list[BaseMessage], add_messages]
    tenant_id: int
    kb_ids: list[int]
    user_id: str
    intent: Literal["rag_kb", "analytics_sql", "ops_mcp", "hybrid_workflow", "unknown"]

    # RAG 知识库检索节点产出（复用 kb_qa.retrieval.engine.RetrievalEngine）
    rag_citations: list[dict[str, Any]]
    rag_context: str

    # Text2SQL 节点产出
    generated_sql: str
    sql_error: str
    sql_retries: int
    query_rows: list[dict[str, Any]]
    chart_spec: dict[str, Any]

    # MCP 高危动作与 Human-in-the-loop 审批状态
    pending_action: dict[str, Any] | None
    approval_decision: Literal["approved", "rejected"] | None

    # 安全护栏：防止多步 Agent 死循环消耗 Token
    step_count: int
