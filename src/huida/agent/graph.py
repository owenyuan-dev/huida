"""LangGraph 状态图组装与编排条件边（含 step_count <= 8 防死循环硬护栏）。"""

from __future__ import annotations

from typing import Any

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph

from huida.agent.nodes import MAX_AGENT_STEPS, AgentDependencies, make_nodes
from huida.agent.state import AgentState


def _route_after_classify(state: AgentState) -> str:
    if int(state.get("step_count") or 0) >= MAX_AGENT_STEPS:
        return "synthesize"
    intent = state.get("intent", "unknown")
    if intent in {"rag_kb", "hybrid_workflow"}:
        return "rag"
    if intent == "analytics_sql":
        return "sql"
    if intent == "ops_mcp":
        return "mcp"
    return "synthesize"


def _route_after_rag(state: AgentState) -> str:
    if int(state.get("step_count") or 0) >= MAX_AGENT_STEPS:
        return "synthesize"
    if state.get("intent") == "hybrid_workflow":
        return "mcp"
    return "synthesize"


def _route_after_mcp(state: AgentState) -> str:
    if int(state.get("step_count") or 0) >= MAX_AGENT_STEPS:
        return "synthesize"
    if state.get("pending_action"):
        return "approval"
    return "synthesize"


def build_agent_graph(deps: AgentDependencies, *, checkpointer: Any | None = None) -> Any:
    """编译统一多智能体 StateGraph（默认 MemorySaver，生产传入 AsyncPostgresSaver）。"""
    nodes = make_nodes(deps)
    builder: StateGraph[AgentState] = StateGraph(AgentState)

    for name, fn in nodes.items():
        builder.add_node(name, fn)

    builder.add_edge(START, "route")
    builder.add_conditional_edges(
        "route",
        _route_after_classify,
        {
            "rag": "rag",
            "sql": "sql",
            "mcp": "mcp",
            "synthesize": "synthesize",
        },
    )
    builder.add_conditional_edges(
        "rag",
        _route_after_rag,
        {
            "mcp": "mcp",
            "synthesize": "synthesize",
        },
    )
    builder.add_edge("sql", "synthesize")
    builder.add_conditional_edges(
        "mcp",
        _route_after_mcp,
        {
            "approval": "approval",
            "synthesize": "synthesize",
        },
    )
    builder.add_edge("approval", "synthesize")
    builder.add_edge("synthesize", END)

    return builder.compile(checkpointer=checkpointer or MemorySaver())
