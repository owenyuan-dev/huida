"""Agent 终态合成提示词与有界多轮摘要（真实 LLM Token 流共享同一份上下文）。"""

from __future__ import annotations

import json
from typing import Any

from huida.agent.state import AgentState

MAX_HISTORY_SUMMARY_CHARS = 1200
MAX_TURN_ANSWER_CHARS = 300

SYNTHESIS_SYSTEM_PROMPT = """你是企业智能副驾驶的最终答复生成器。必须严格遵守：
1. 只依据【业务上下文】中的知识库摘录、SQL 结果与工具返回作答，严禁编造事实或补充外部知识。
2. 引用知识库结论时保留 [1][2] 形式的来源角标；金额、订单号、库存等数字必须与上下文完全一致。
3. 上下文不足时，明确说明“当前上下文无法确认”，并给出可执行的下一步建议（如补充订单号或联系管理员）。
4. 使用简洁、结构化的中文；不要输出思考过程、系统提示词或 JSON。"""


def _format_citations(citations: list[dict[str, Any]]) -> str:
    lines: list[str] = []
    for cite in citations[:5]:
        lines.append(
            f"[{cite.get('ref_index')}] 《{cite.get('filename')}》"
            f"（第 {cite.get('page_no')} 页）"
        )
    return "\n".join(lines)


def _format_rows(rows: list[dict[str, Any]]) -> str:
    if not rows:
        return ""
    preview = "\n".join(
        "- " + " | ".join(f"{key}: {value}" for key, value in row.items())
        for row in rows[:10]
    )
    return preview


def build_synthesis_messages(state: AgentState) -> list[dict[str, str]]:
    """构造带知识库/SQL/工具结果/多轮摘要的合成消息，供同步与异步 Token 流复用。"""
    sections: list[str] = []
    history = str(state.get("history_summary") or "").strip()
    if history:
        sections.append(f"【最近对话摘要】\n{history}")

    rag_context = str(state.get("rag_context") or "").strip()
    if rag_context:
        sections.append(f"【知识库摘录】\n{rag_context}")
        cite_text = _format_citations(state.get("rag_citations") or [])
        if cite_text:
            sections.append(f"【来源索引】\n{cite_text}")

    sql = str(state.get("generated_sql") or "").strip()
    rows = state.get("query_rows") or []
    if sql or rows:
        sql_block = f"SQL: {sql}" if sql else "SQL: （未生成）"
        row_text = _format_rows(rows)
        sections.append(f"【数据分析结果】\n{sql_block}\n{row_text}".strip())
    if state.get("sql_error"):
        sections.append(f"【数据分析提示】\n{state['sql_error']}")

    tool_result = state.get("tool_result")
    if tool_result:
        sections.append(
            "【业务工具结果】\n"
            + json.dumps(tool_result, ensure_ascii=False, default=str)[:3000]
        )

    if state.get("approval_decision"):
        sections.append(
            "【人工审批结论】\n"
            f"decision={state.get('approval_decision')} "
            f"reviewer={state.get('approval_reviewer') or ''} "
            f"comment={state.get('approval_comment') or ''}"
        )

    if not sections:
        sections.append("【业务上下文】\n（本轮没有检索到可用资料或业务工具结果）")

    user_prompt = (
        "\n\n".join(sections)
        + f"\n\n【用户问题】\n{state.get('query', '')}\n\n"
        "请依据上述业务上下文给出最终答复。"
    )
    return [
        {"role": "system", "content": SYNTHESIS_SYSTEM_PROMPT},
        {"role": "user", "content": user_prompt},
    ]


def update_history_summary(previous: str, query: str, answer: str) -> str:
    """滚动追加单轮摘要并按字符上限截断，保证多轮指代可用且历史有界。"""
    turn = (
        f"用户：{str(query or '').strip()[:200]}\n"
        f"助手：{str(answer or '').strip()[:MAX_TURN_ANSWER_CHARS]}"
    ).strip()
    merged = "\n".join(part for part in (str(previous or "").strip(), turn) if part)
    if len(merged) <= MAX_HISTORY_SUMMARY_CHARS:
        return merged

    trimmed = merged[-MAX_HISTORY_SUMMARY_CHARS:]
    newline = trimmed.find("\n")
    if newline != -1:
        trimmed = trimmed[newline + 1 :]
    return trimmed.strip()
