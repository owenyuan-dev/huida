"""LangGraph 多智能体执行节点实现（零阻塞异步、复用既有 RAG 与 Text2SQL、桥接 Java MCP 与 HITL）。"""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator, Awaitable, Callable
from dataclasses import dataclass
from typing import Any

from fastapi.concurrency import run_in_threadpool
from langgraph.config import get_stream_writer
from langgraph.types import interrupt

from huida.agent.biz_client import JavaBizClient
from huida.agent.router import RouteDecision, classify_intent
from huida.agent.state import AgentState
from huida.agent.synthesis import update_history_summary
from huida.generation.chat import build_citation_context
from huida.observability.metrics import AGENT_REFUSALS_TOTAL
from huida.retrieval.engine import RetrievalEngine
from huida.text2sql.executor import Text2SQLExecutor

logger = logging.getLogger(__name__)

MAX_AGENT_STEPS = 8

AsyncSynthesizeFn = Callable[[AgentState], Awaitable[str]]
AsyncSynthesizeStreamFn = Callable[[AgentState], AsyncIterator[str]]
AsyncRouteFn = Callable[[str, str], Awaitable[RouteDecision | None]]


@dataclass
class AgentDependencies:
    """显式注入全部外部依赖，便于生产挂载与离线确定性单测。"""

    retrieval_engine: RetrievalEngine | None = None
    text2sql_executor: Text2SQLExecutor | None = None
    biz_client: JavaBizClient | None = None
    synthesize_fn: AsyncSynthesizeFn | None = None
    synthesize_stream_fn: AsyncSynthesizeStreamFn | None = None
    route_fn: AsyncRouteFn | None = None
    max_context_chars: int = 8000


def build_chart_spec(rows: list[dict[str, Any]], *, title: str = "数据分析结果") -> dict[str, Any]:
    """当 SQL 查询返回含维度列与数值列的聚合结果时，自动生成 ECharts 柱状图配置。"""
    if not rows:
        return {}
    sample = rows[0]
    if len(sample) < 2:
        return {}
    label_col = ""
    metric_cols: list[str] = []
    for key, val in sample.items():
        if isinstance(val, (int, float)) and not isinstance(val, bool):
            metric_cols.append(key)
        elif not label_col:
            label_col = key
    if not label_col or not metric_cols:
        return {}
    return {
        "type": "bar",
        "title": title,
        "xField": label_col,
        "categories": [str(r.get(label_col, "")) for r in rows[:20]],
        "series": [
            {
                "name": col,
                "data": [float(r.get(col) or 0) for r in rows[:20]],
            }
            for col in metric_cols[:3]
        ],
    }


def _default_synthesize_answer(state: AgentState) -> str:
    """确定性结构化答复拼装（离线/降级/HITL 终态均清晰可读，绝不编造事实）。"""
    parts: list[str] = []

    if state.get("approval_decision") == "approved":
        pending = state.get("pending_action") or {}
        order_no = pending.get("order_no") or state.get("extracted_order_no") or ""
        amount = pending.get("amount", "")
        reviewer = state.get("approval_reviewer") or "管理员"
        comment = state.get("approval_comment") or ""
        msg = f"审批已通过（审批人：{reviewer}）。订单 `{order_no}`（金额 ¥{amount}）退款已完成。"
        if comment:
            msg += f" 审批意见：{comment}"
        return msg

    if state.get("approval_decision") == "rejected":
        pending = state.get("pending_action") or {}
        order_no = pending.get("order_no") or state.get("extracted_order_no") or ""
        reviewer = state.get("approval_reviewer") or "管理员"
        comment = state.get("approval_comment") or ""
        msg = f"审批已驳回（审批人：{reviewer}）。订单 `{order_no}` 退款申请未通过，原订单状态已恢复。"
        if comment:
            msg += f" 驳回理由：{comment}"
        return msg

    if state.get("rag_refused") and state.get("intent") == "rag_kb":
        parts.append("根据当前部门与密级权限范围内检索到的企业知识库资料，暂无法确认该问题的准确答案。")
    elif state.get("rag_citations"):
        cites = state["rag_citations"]
        summary_lines = [
            f"[{c['ref_index']}] 《{c['filename']}》（第 {c['page_no']} 页）：{str(c['snippet'])[:160]}"
            for c in cites[:3]
        ]
        parts.append("【知识库制度依据】\n" + "\n".join(summary_lines))

    if state.get("sql_error"):
        parts.append(f"【数据分析提示】查询未能执行：{state['sql_error']}")
    elif state.get("query_rows") is not None and state.get("generated_sql"):
        rows = state["query_rows"]
        if not rows:
            parts.append("【数据分析结果】当前部门权限范围内未查询到符合条件的数据记录。")
        else:
            preview = "\n".join(
                "- " + " | ".join(f"{k}: {v}" for k, v in row.items()) for row in rows[:10]
            )
            parts.append(f"【数据分析结果】（共 {len(rows)} 条）\n{preview}")

    tool_result = state.get("tool_result")
    if tool_result:
        tool_name = state.get("tool_name", "")
        if tool_name == "get_order_detail":
            if tool_result.get("found") and isinstance(tool_result.get("order"), dict):
                o = tool_result["order"]
                parts.append(
                    f"【订单详情】订单 `{o.get('orderNo')}`｜商品：{o.get('productName')}｜"
                    f"金额：¥{o.get('totalAmount')}｜状态：{o.get('status')}｜部门：{o.get('departmentCode')}"
                )
            else:
                parts.append(f"【订单查询】{tool_result.get('message', '未找到订单')}")
        elif tool_name == "check_inventory":
            items = tool_result.get("items") or []
            if items:
                lines = [
                    f"- `{it.get('skuCode')}` {it.get('name')}：库存 {it.get('stock')}，单价 ¥{it.get('price')}"
                    for it in items[:10]
                ]
                parts.append("【实时库存】\n" + "\n".join(lines))
            else:
                parts.append(f"【库存查询】{tool_result.get('message', '未找到匹配商品库存')}")
        elif tool_name == "create_refund_draft":
            if tool_result.get("ok"):
                parts.append(
                    f"【退款结果】订单 `{tool_result.get('orderNo')}`（金额 ¥{tool_result.get('amount')}）："
                    f"{tool_result.get('message', '已处理')}（当前状态：{tool_result.get('orderStatus')}）"
                )
            else:
                parts.append(f"【退款失败】{tool_result.get('message', '退款发起失败')}")

    if not parts:
        return state.get("error") or "已完成处理，但暂未检索到可用业务信息。"
    return "\n\n".join(parts)


def make_nodes(deps: AgentDependencies) -> dict[str, Callable[[AgentState], Awaitable[dict[str, Any]]]]:
    """构造 LangGraph 各异步节点函数集合。"""

    async def route_node(state: AgentState) -> dict[str, Any]:
        step = int(state.get("step_count") or 0) + 1
        query = state.get("query", "")
        decision = classify_intent(query)
        # 确定性规则未命中时，才调用轻量 LLM 兜底（不会破坏既有快路径）
        if decision.ambiguous and deps.route_fn is not None:
            try:
                llm_decision = await deps.route_fn(query, state.get("history_summary") or "")
            except Exception as exc:
                logger.warning("LLM route fallback failed (%s); keeping rule decision.", exc.__class__.__name__)
                llm_decision = None
            if llm_decision is not None:
                decision = llm_decision
        return {
            "step_count": step,
            "intent": decision.intent,
            "resolved_query": decision.resolved_query or query,
            "extracted_order_no": decision.order_no,
            "extracted_keyword": decision.keyword,
            "wants_refund": decision.wants_refund,
            "refund_reason": decision.refund_reason,
        }

    async def rag_node(state: AgentState) -> dict[str, Any]:
        step = int(state.get("step_count") or 0) + 1
        if deps.retrieval_engine is None:
            return {"step_count": step, "rag_citations": [], "rag_context": "", "rag_refused": True}

        trace = await run_in_threadpool(
            deps.retrieval_engine.retrieve,
            state.get("resolved_query") or state.get("query", ""),
            kb_ids=state.get("kb_ids"),
            max_security_level=state.get("max_security_level", 1),
            allowed_departments=state.get("allowed_departments") or ["public"],
        )
        context_text, citations = build_citation_context(
            trace.final_candidates,
            use_parent_context=True,
            max_context_chars=deps.max_context_chars,
        )
        policy_citation = ""
        if citations:
            top = citations[0]
            policy_citation = (
                f"[{top['ref_index']}] {top['filename']}（第 {top['page_no']} 页）："
                f"{str(top['snippet'])[:200]}"
            )
        if trace.is_refused:
            AGENT_REFUSALS_TOTAL.labels(intent=state.get("intent", "unknown")).inc()
        return {
            "step_count": step,
            "rag_citations": citations,
            "rag_context": context_text,
            "policy_citation": policy_citation,
            "rag_refused": bool(trace.is_refused),
        }

    async def sql_node(state: AgentState) -> dict[str, Any]:
        step = int(state.get("step_count") or 0) + 1
        if deps.text2sql_executor is None:
            return {"step_count": step, "sql_error": "数据分析引擎未启用"}

        res = await deps.text2sql_executor.run(
            state.get("resolved_query") or state.get("query", ""),
            allowed_departments=state.get("allowed_departments") or ["public"],
        )
        if not res.ok:
            return {
                "step_count": step,
                "generated_sql": res.sql,
                "sql_error": res.error,
                "sql_retries": res.retries,
                "sql_blocked": res.blocked_by_guard,
                "query_rows": [],
                "chart_spec": {},
            }
        return {
            "step_count": step,
            "generated_sql": res.sql,
            "sql_error": "",
            "sql_retries": res.retries,
            "sql_blocked": False,
            "query_rows": res.rows,
            "chart_spec": build_chart_spec(res.rows, title=state.get("query", "")[:32]),
        }

    async def mcp_node(state: AgentState) -> dict[str, Any]:
        step = int(state.get("step_count") or 0) + 1
        if deps.biz_client is None:
            return {"step_count": step, "error": "业务工具桥接未配置"}

        depts = state.get("allowed_departments") or ["public"]
        rid = state.get("request_id") or ""
        order_no = state.get("extracted_order_no") or ""
        wants_refund = bool(state.get("wants_refund"))

        if wants_refund and not order_no:
            return {
                "step_count": step,
                "tool_name": "create_refund_draft",
                "tool_result": {
                    "ok": False,
                    "message": "发起退款前请提供明确的订单号（例如 ORD-20261205-003）。",
                },
                "pending_action": None,
            }

        if wants_refund and order_no:
            res = await deps.biz_client.create_refund_draft(
                order_no=order_no,
                reason=state.get("refund_reason") or "员工申请售后退款",
                allowed_departments=depts,
                thread_id=state.get("thread_id") or "",
                policy_citation=state.get("policy_citation") or "",
                requester=state.get("user_id") or "agent",
                request_id=rid,
            )
            pending_action: dict[str, Any] | None = None
            # 仅对新创建的待审批单进入 interrupt() 挂起；幂等命中旧审批单时不制造僵尸挂起线程
            if res.get("ok") and res.get("requiresHumanApproval") and not res.get("idempotentHit"):
                pending_action = {
                    "action_type": "refund_order",
                    "approval_id": res.get("approvalId"),
                    "order_no": res.get("orderNo") or order_no,
                    "department_code": res.get("departmentCode") or "",
                    "amount": res.get("amount"),
                    "threshold": res.get("threshold"),
                    "reason": state.get("refund_reason") or "售后退款",
                    "policy_citation": state.get("policy_citation") or "",
                    "thread_id": state.get("thread_id") or "",
                }
            return {
                "step_count": step,
                "tool_name": "create_refund_draft",
                "tool_result": res,
                "pending_action": pending_action,
            }

        if order_no:
            res = await deps.biz_client.get_order_detail(
                order_no=order_no,
                allowed_departments=depts,
                request_id=rid,
            )
            return {
                "step_count": step,
                "tool_name": "get_order_detail",
                "tool_result": res,
                "pending_action": None,
            }

        keyword = state.get("extracted_keyword") or state.get("resolved_query") or state.get("query", "")
        res = await deps.biz_client.check_inventory(
            keyword=keyword,
            allowed_departments=depts,
            request_id=rid,
        )
        return {
            "step_count": step,
            "tool_name": "check_inventory",
            "tool_result": res,
            "pending_action": None,
        }

    async def approval_node(state: AgentState) -> dict[str, Any]:
        """大额高危退款触发 LangGraph interrupt() 挂起，等待 Java 审批落定后 Command(resume) 恢复。"""
        step = int(state.get("step_count") or 0) + 1
        pending = state.get("pending_action") or {}
        resume_payload = interrupt(
            {
                "type": "human_approval_required",
                "action_type": pending.get("action_type", "refund_order"),
                "approval_id": pending.get("approval_id"),
                "order_no": pending.get("order_no"),
                "amount": pending.get("amount"),
                "threshold": pending.get("threshold"),
                "reason": pending.get("reason", ""),
                "policy_citation": pending.get("policy_citation", ""),
                "thread_id": state.get("thread_id", ""),
            }
        )
        decision = "rejected"
        reviewer = "admin"
        comment = ""
        if isinstance(resume_payload, dict):
            raw_decision = str(resume_payload.get("decision", "")).strip().lower()
            decision = "approved" if raw_decision == "approved" else "rejected"
            reviewer = str(resume_payload.get("reviewer") or "admin")
            comment = str(resume_payload.get("comment") or "")
        return {
            "step_count": step,
            "approval_decision": decision,
            "approval_reviewer": reviewer,
            "approval_comment": comment,
        }

    async def synthesize_node(state: AgentState) -> dict[str, Any]:
        step = int(state.get("step_count") or 0) + 1
        try:
            writer = get_stream_writer()
        except Exception:
            writer = None

        def _finish(answer: str) -> dict[str, Any]:
            return {
                "step_count": step,
                "final_answer": answer,
                "history_summary": update_history_summary(
                    state.get("history_summary") or "",
                    state.get("query", ""),
                    answer,
                ),
            }

        # 检索拒答时禁止 LLM 复述问题，避免把越权关键词原样回显造成“看似泄漏”
        if deps.retrieval_engine is not None and state.get("rag_refused") and not state.get("tool_result") and not state.get("generated_sql"):
            return _finish(_default_synthesize_answer(state))

        # 审批恢复/驳回场景由确定性状态文案兜底，禁止 LLM 改写审批结论
        if not state.get("approval_decision"):
            if deps.synthesize_stream_fn is not None:
                parts: list[str] = []
                try:
                    async for token in deps.synthesize_stream_fn(state):
                        if not token:
                            continue
                        parts.append(token)
                        if writer is not None:
                            writer({"type": "token", "content": token})
                    answer = "".join(parts).strip()
                    if answer:
                        return _finish(answer)
                except Exception as exc:
                    logger.warning(
                        "LLM synthesize_stream_fn failed (%s); using partial/structured fallback.",
                        exc.__class__.__name__,
                    )
                    partial = "".join(parts).strip()
                    if partial:
                        return _finish(partial)

            if deps.synthesize_fn is not None:
                try:
                    answer = await deps.synthesize_fn(state)
                    if answer and answer.strip():
                        return _finish(answer.strip())
                except Exception as exc:
                    logger.warning("LLM synthesize_fn failed (%s); using structured fallback.", exc.__class__.__name__)

        return _finish(_default_synthesize_answer(state))

    return {
        "route": route_node,
        "rag": rag_node,
        "sql": sql_node,
        "mcp": mcp_node,
        "approval": approval_node,
        "synthesize": synthesize_node,
    }
