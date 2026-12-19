"""LangGraph 一体化企业 Agent 状态定义（单企业私有化部门/密级权限模型）。"""

from __future__ import annotations

from typing import Annotated, Any, Literal, TypedDict

from langchain_core.messages import BaseMessage
from langgraph.graph.message import add_messages

AgentIntent = Literal["rag_kb", "analytics_sql", "ops_mcp", "hybrid_workflow", "unknown"]


class AgentState(TypedDict, total=False):
    """统一承载知识库 RAG（含密级 ACL）、Text2SQL 报表查询、MCP 业务桥接与人工审批状态。"""

    messages: Annotated[list[BaseMessage], add_messages]
    thread_id: str
    query: str
    allowed_departments: list[str]
    max_security_level: int
    kb_ids: list[int] | None
    user_id: str
    request_id: str

    intent: AgentIntent
    # 规则未命中时由轻量 LLM 结合多轮摘要改写后的可独立检索查询
    resolved_query: str
    # 有界多轮摘要（最多 MAX_HISTORY_SUMMARY_CHARS 字符）
    history_summary: str
    extracted_order_no: str
    extracted_keyword: str
    wants_refund: bool
    refund_reason: str

    # RAG 知识库检索节点产出（复用 huida.retrieval.engine.RetrievalEngine）
    rag_citations: list[dict[str, Any]]
    rag_context: str
    policy_citation: str
    rag_refused: bool

    # Text2SQL 节点产出（只读连接池 + 部门权限注入）
    generated_sql: str
    sql_error: str
    sql_retries: int
    sql_blocked: bool
    query_rows: list[dict[str, Any]]
    chart_spec: dict[str, Any]

    # MCP 业务工具（经 Java 内部签名 API）与 Human-in-the-Loop 审批状态
    tool_name: str
    tool_result: dict[str, Any]
    pending_action: dict[str, Any] | None
    approval_decision: Literal["approved", "rejected"] | None
    approval_reviewer: str
    approval_comment: str

    # 终态输出与安全护栏
    final_answer: str
    step_count: int
    error: str
