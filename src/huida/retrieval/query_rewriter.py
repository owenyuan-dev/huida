"""查询改写与子问题拆解器：处理多轮指代消解与跨文档/复合对比问法，零开销快速放行简单单跳提问。"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass

from huida.providers.llm import LLMProvider

CONTEXT_PREFIX_RE = re.compile(r"^\[([^\]]+)\]\s*(?:当前问题:)?\s*(.+)$", re.S)
DECOMPOSE_CUES = (
    "分别",
    "各自",
    "共同点",
    "异同",
    "区别",
    "对比",
    "比较",
    "以及",
    "同时",
    "和",
    "与",
)


@dataclass
class RewriteResult:
    standalone_query: str
    sub_queries: list[str]
    rewritten: bool = False


def needs_query_rewrite(query: str) -> bool:
    """启发式前置门控：仅在存在上下文前缀、多问句或明显对比/复合结构时触发改写，简单问 0ms 直通。"""
    q = (query or "").strip()
    if not q:
        return False
    if CONTEXT_PREFIX_RE.match(q):
        return True
    if q.count("？") + q.count("?") >= 2:
        return True
    if len(q) >= 18 and any(cue in q for cue in DECOMPOSE_CUES):
        # 对常见“A和B的区别/共同点”或较长复合句才拆解
        if any(strong in q for strong in ("分别", "各自", "共同点", "异同", "区别", "对比", "以及", "同时")) or len(q) >= 28:
            return True
    return False


def _extract_json_dict(raw: str) -> dict:
    cleaned = raw.strip()
    if "```" in cleaned:
        cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", cleaned, flags=re.S).strip()
    m = re.search(r"\{.*\}", cleaned, flags=re.S)
    if not m:
        return {}
    try:
        data = json.loads(m.group(0))
        return data if isinstance(data, dict) else {}
    except json.JSONDecodeError:
        return {}


def rewrite_and_decompose_query(
    query: str,
    llm_provider: LLMProvider | None,
    *,
    max_sub_queries: int = 3,
) -> RewriteResult:
    """将带历史对话前缀或复合多子问的提问改写为独立检索句，并按需拆分为最多 3 个子查询。"""
    raw_q = (query or "").strip()
    if not raw_q or llm_provider is None or not needs_query_rewrite(raw_q):
        m = CONTEXT_PREFIX_RE.match(raw_q)
        clean = m.group(2).strip() if m else raw_q
        return RewriteResult(standalone_query=clean or raw_q, sub_queries=[clean or raw_q], rewritten=False)

    prompt = (
        "你是企业知识库检索查询优化器。请分析用户提问：\n"
        "1) 若提问前带有对话历史或业务上下文，请做指代消解并还原为1句完整独立的检索问句（standalone）；\n"
        "2) 若提问包含多个子问题或对比双方（如“A与B的区别/共同点”、“分别介绍X和Y”），请拆分为 2~3 条独立的子检索短句（sub_queries）；若本就是单一明确问题，sub_queries 只放这 1 条即可。\n"
        "严格输出合法 JSON（不要解释）：\n"
        '{"standalone": "...", "sub_queries": ["...", "..."]}\n\n'
        f"用户输入：{raw_q}"
    )
    try:
        resp = llm_provider.chat(
            messages=[{"role": "user", "content": prompt}],
            temperature=0.0,
            max_tokens=256,
        )
        parsed = _extract_json_dict(resp)
        standalone = str(parsed.get("standalone") or "").strip() or raw_q
        raw_subs = parsed.get("sub_queries") or []
        subs = [str(s).strip() for s in raw_subs if str(s).strip()]
        dedup_subs: list[str] = []
        for s in subs:
            if s not in dedup_subs:
                dedup_subs.append(s)
        if not dedup_subs:
            dedup_subs = [standalone]
        return RewriteResult(
            standalone_query=standalone,
            sub_queries=dedup_subs[:max_sub_queries],
            rewritten=(len(dedup_subs) > 1 or standalone != raw_q),
        )
    except Exception:
        m = CONTEXT_PREFIX_RE.match(raw_q)
        clean = m.group(2).strip() if m else raw_q
        return RewriteResult(standalone_query=clean or raw_q, sub_queries=[clean or raw_q], rewritten=False)
