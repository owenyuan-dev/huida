"""LangGraph 意图路由与实体提取器（支持确定性规则快路径 + 可选 LLM 兜底分类）。"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass

from huida.agent.state import AgentIntent

_ORDER_NO_RE = re.compile(r"\bORD-[A-Za-z0-9_-]{4,36}\b", re.IGNORECASE)
_REFUND_CUES = ("退款", "退货", "退单", "申请退", "发起退", "refund")
_REFUND_ACTION_CUES = ("发起退", "申请退", "办理退", "帮我退", "我要退", "退单", "create refund")
_READONLY_QUESTION_CUES = ("吗", "能否", "可以退", "是否", "进度", "状态", "规则", "规定", "政策", "条款", "怎么退", "如何退")
_POLICY_CUES = ("制度", "规范", "政策", "条款", "条件", "流程", "手册", "规定", "白皮书", "权限", "报销", "要求")
_INVENTORY_CUES = ("库存", "还有多少", "剩余", "现货", "备件", "sku", "缺货")
_SQL_CUES = (
    "统计",
    "汇总",
    "总额",
    "销售额",
    "订单数",
    "排名",
    "前 3",
    "前3",
    "top",
    "柱状图",
    "折线图",
    "报表",
    "分析",
    "各渠道",
    "各部门",
    "drop table",
    "delete from",
    "select ",
    "所有订单",
)


@dataclass(frozen=True)
class RouteDecision:
    intent: AgentIntent
    order_no: str = ""
    keyword: str = ""
    wants_refund: bool = False
    refund_reason: str = ""
    # 规则是否命中；规则未命中的 rag_kb 默认值可交由轻量 LLM 路由兜底复核
    ambiguous: bool = False
    # LLM 结合多轮摘要解析后的查询（用于 RAG/Text2SQL/库存检索）
    resolved_query: str = ""


_ALLOWED_LLM_INTENTS = {"rag_kb", "analytics_sql", "ops_mcp", "hybrid_workflow"}

ROUTER_SYSTEM_PROMPT = """你是企业智能副驾驶的意图路由器。根据用户当前问题与最近对话摘要，只输出一个严格 JSON 对象：
{"intent":"rag_kb|analytics_sql|ops_mcp|hybrid_workflow","resolved_query":"...","order_no":"ORD-...","keyword":"...","wants_refund":false}

规则：
1. 制度/规范/流程/政策问答 → rag_kb；统计/汇总/排名/图表 → analytics_sql；订单查询/库存/退款动作 → ops_mcp；同时需要制度依据与订单退款操作 → hybrid_workflow。
2. 若当前问题含“它/那个订单/上面那个”等指代，必须结合【最近对话摘要】把 resolved_query 改写成可独立检索的完整问题，禁止编造摘要中不存在的事实。
3. order_no 仅填写问题或摘要中真实出现的订单号；wants_refund 仅在用户明确要求发起/办理退款时为 true。
4. 无法判断时 intent 输出 rag_kb。只输出 JSON，不要 Markdown 代码块或解释。"""


def build_route_messages(query: str, history_summary: str = "") -> list[dict[str, str]]:
    """构造轻量 LLM 路由消息；仅规则未命中的模糊查询才会调用。"""
    history = (history_summary or "").strip()
    user_prompt = (
        f"【最近对话摘要】\n{history or '（无）'}\n\n"
        f"【当前问题】\n{query}\n\n"
        "请输出严格 JSON："
    )
    return [
        {"role": "system", "content": ROUTER_SYSTEM_PROMPT},
        {"role": "user", "content": user_prompt},
    ]


def parse_route_response(raw: str, *, query: str) -> RouteDecision | None:
    """解析 LLM 路由 JSON；非法输出返回 None，由确定性规则兜底。"""
    text = (raw or "").strip()
    if not text:
        return None
    match = re.search(r"\{.*\}", text, flags=re.DOTALL)
    if not match:
        return None
    try:
        data = json.loads(match.group(0))
    except json.JSONDecodeError:
        return None
    if not isinstance(data, dict):
        return None
    intent = str(data.get("intent") or "").strip()
    if intent not in _ALLOWED_LLM_INTENTS:
        return None
    order_match = _ORDER_NO_RE.search(str(data.get("order_no") or ""))
    order_no = order_match.group(0).upper() if order_match else ""
    resolved_query = str(data.get("resolved_query") or "").strip() or query
    keyword = str(data.get("keyword") or "").strip()[:48]
    wants_refund = bool(data.get("wants_refund"))
    return RouteDecision(
        intent=intent,  # type: ignore[arg-type]
        order_no=order_no,
        keyword=keyword,
        wants_refund=wants_refund,
        refund_reason=_extract_refund_reason(query, order_no) if wants_refund else "",
        ambiguous=False,
        resolved_query=resolved_query,
    )


def _extract_inventory_keyword(query: str) -> str:
    cleaned = query.strip()
    for noise in (
        "帮我",
        "请",
        "查一下",
        "查询",
        "查看",
        "还有多少",
        "库存",
        "剩余",
        "多少",
        "一下",
        "目前",
        "的",
        "？",
        "?",
    ):
        cleaned = cleaned.replace(noise, " ")
    tokens = [tok.strip() for tok in cleaned.split() if tok.strip()]
    return tokens[0] if tokens else query.strip()[:24]


def _extract_refund_reason(query: str, order_no: str) -> str:
    match = re.search(r"(?:原因(?:是|为)?|[（(])([^）)。\n]{2,80})", query)
    if match:
        return match.group(1).strip("：: ，,")
    stripped = query.replace(order_no, "").strip()
    return stripped[:120] if stripped else "员工通过智能副驾驶发起售后退款"


def classify_intent(query: str) -> RouteDecision:
    """结合业务实体与语义特征进行高精度低延迟意图路由。"""
    text = (query or "").strip()
    lowered = text.lower()
    if not text:
        return RouteDecision(intent="unknown")

    order_match = _ORDER_NO_RE.search(text)
    order_no = order_match.group(0).upper() if order_match else ""
    has_explicit_refund_action = any(cue in lowered for cue in _REFUND_ACTION_CUES)
    is_readonly_question = any(cue in lowered for cue in _READONLY_QUESTION_CUES)
    # 严防纯只读咨询（如“订单 ORD-1 可以退款吗？”“查询退款进度”）误触发不可逆小额直退
    wants_refund = bool(
        has_explicit_refund_action
        or (order_no and any(cue in lowered for cue in _REFUND_CUES) and not is_readonly_question)
    )
    mentions_policy = any(cue in lowered for cue in _POLICY_CUES)
    mentions_inventory = any(cue in lowered for cue in _INVENTORY_CUES)
    mentions_sql = any(cue in lowered for cue in _SQL_CUES)

    # 1. 同时涉及制度条款 + 订单/退款操作 → hybrid_workflow（先 RAG 查制度再 MCP 查单/发起退款）
    if (order_no or wants_refund) and mentions_policy:
        return RouteDecision(
            intent="hybrid_workflow",
            order_no=order_no,
            wants_refund=wants_refund,
            refund_reason=_extract_refund_reason(text, order_no) if wants_refund else "",
        )

    # 2. 明确 SQL 报表/聚合/安全对抗 SQL 语句 → analytics_sql
    if mentions_sql and not order_no:
        return RouteDecision(intent="analytics_sql")

    # 3. 明确订单号或退款操作 → ops_mcp
    if order_no or wants_refund:
        return RouteDecision(
            intent="ops_mcp",
            order_no=order_no,
            wants_refund=wants_refund,
            refund_reason=_extract_refund_reason(text, order_no) if wants_refund else "",
        )

    # 4. 库存实时查询 → ops_mcp
    if mentions_inventory:
        return RouteDecision(
            intent="ops_mcp",
            keyword=_extract_inventory_keyword(text),
        )

    # 5. 默认知识库制度/手册问答 → rag_kb；无任何规则线索时标记 ambiguous，交给 LLM 兜底复核
    return RouteDecision(intent="rag_kb", ambiguous=not mentions_policy)
