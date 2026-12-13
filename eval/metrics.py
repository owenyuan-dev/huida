"""RAG 评测指标计算：经典 IR 检索指标 + 异源裁判 RAGAS 四维指标 + 拒答/引用可靠性指标。"""

from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass
from typing import Any

from huida.config import Settings
from huida.providers.llm import LLMProvider

CITATION_RE = re.compile(r"\[\d+\]")
REFUSAL_CUES = (
    "暂无法确认",
    "无法确认该问题",
    "未提供",
    "未提及",
    "未包含",
    "没有提供",
    "没有提及",
    "资料中不存在",
    "超出知识库",
    "无法回答",
    "无法从参考资料",
    "暂无相关",
)


@dataclass
class RetrievalIRMetrics:
    hit_at_k: float
    mrr_at_k: float
    ndcg_at_k: float


@dataclass
class RagasScores:
    context_precision: float
    context_recall: float
    faithfulness: float
    response_relevancy: float
    judge_model: str = ""
    raw_reason: str = ""


def is_answer_refusal(answer: str, threshold_refused: bool) -> bool:
    """双重拒答识别：前置重排阈值拒答 OR 回答首句明确声明拒答/无引用支撑的语义拒答。"""
    if threshold_refused:
        return True
    normalized = (answer or "").strip()
    if not normalized:
        return False
    # 明确拒答模板出现在开头（避免“已准确回答但末尾附注‘未提供更多信息’”被误判为拒答）
    first_para = normalized.splitlines()[0]
    if any(cue in first_para for cue in ("暂无法确认", "无法确认该问题", "无法回答", "资料中不存在", "超出知识库")):
        return True
    if not has_inline_citation(normalized) and any(cue in normalized for cue in REFUSAL_CUES):
        return True
    return False


def has_inline_citation(answer: str) -> bool:
    return bool(CITATION_RE.search(answer or ""))


def _chunk_is_relevant(
    chunk: dict[str, Any],
    expected_doc: str | None,
    expected_pages: list[int],
    expected_keywords: list[str],
) -> bool:
    """判定检索片段是否命中标准来源（文档名匹配 + 页码命中或关键词覆盖达标）。"""
    if not expected_doc:
        return False
    if chunk.get("filename") != expected_doc:
        return False

    page_no = chunk.get("page_no")
    if expected_pages and page_no in expected_pages:
        return True

    haystack = f"{chunk.get('snippet', '')}\n{chunk.get('parent_content', '')}".lower()
    if expected_keywords:
        hits = sum(1 for kw in expected_keywords if kw.lower() in haystack)
        return hits >= max(1, math.ceil(len(expected_keywords) * 0.4))
    return False


def compute_ir_metrics(
    citations: list[dict[str, Any]],
    *,
    expected_doc: str | None,
    expected_pages: list[int],
    expected_keywords: list[str],
    k: int = 5,
) -> RetrievalIRMetrics:
    """计算 Recall@K（单问命中率）、MRR@K 与 NDCG@K。"""
    top = citations[:k]
    rels = [
        1 if _chunk_is_relevant(c, expected_doc, expected_pages, expected_keywords) else 0
        for c in top
    ]

    hit = 1.0 if any(rels) else 0.0
    mrr = 0.0
    for idx, r in enumerate(rels, start=1):
        if r == 1:
            mrr = 1.0 / idx
            break

    dcg = sum(r / math.log2(idx + 1) for idx, r in enumerate(rels, start=1))
    ideal_ones = sum(rels)
    idcg = sum(1.0 / math.log2(idx + 1) for idx in range(1, ideal_ones + 1))
    ndcg = (dcg / idcg) if idcg > 0 else 0.0

    return RetrievalIRMetrics(hit_at_k=hit, mrr_at_k=mrr, ndcg_at_k=ndcg)


def compute_refusal_f1(pairs: list[tuple[bool, bool]]) -> dict[str, float]:
    """根据 (expected_unanswerable, predicted_refused) 列表计算拒答 Precision / Recall / F1。"""
    tp = sum(1 for exp, pred in pairs if exp and pred)
    fp = sum(1 for exp, pred in pairs if (not exp) and pred)
    fn = sum(1 for exp, pred in pairs if exp and (not pred))

    precision = tp / (tp + fp) if (tp + fp) > 0 else 1.0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 1.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0
    return {
        "refusal_precision": round(precision, 4),
        "refusal_recall": round(recall, 4),
        "refusal_f1": round(f1, 4),
    }


JUDGE_SYSTEM_PROMPT = """你是一位严格客观的 RAG（检索增强生成）系统学术评测裁判。
请依据 RAGAS 四个标准维度，对给定问答样本在 [0.0, 1.0] 区间内给出精确两位小数打分，并严格输出合法 JSON（不要使用 Markdown 代码块）：
{
  "context_precision": 0.00,
  "context_recall": 0.00,
  "faithfulness": 0.00,
  "response_relevancy": 0.00,
  "reason": "不超过40字的简短扣分/评分依据"
}

评分细则：
1. context_precision（上下文精确度）：检索到的参考资料中有用信息占比及是否排在前列（无关噪音越多分越低；若无参考资料则为 0）。
2. context_recall（上下文召回率）：回答标准答案（ground_truth）所需的全部关键事实，在检索上下文中被覆盖的比例。
3. faithfulness（忠实度/防幻觉）：模型回答中的每条事实是否完全由参考资料支撑，无凭空编造；若资料不足且模型如实拒答，忠实度为 1.0。
4. response_relevancy（答案相关性）：模型回答是否直接、准确、完整地回应了用户问题（若为无答案题且正确拒答则为 1.0，胡编乱造则为 0.0）。"""


class RagasJudge:
    """基于异源大模型的 RAGAS 四维自动化裁判（规避同源模型自评偏见）。"""

    def __init__(self, settings: Settings) -> None:
        self.llm = LLMProvider(settings, provider=settings.judge_provider, for_judge=True)
        self.model_name = self.llm.model

    def score(
        self,
        *,
        question: str,
        ground_truth: str,
        answer: str,
        contexts: list[str],
        is_unanswerable: bool,
    ) -> RagasScores:
        ctx_block = "\n---\n".join(c[:1000] for c in contexts[:5]) if contexts else "（未检索到上下文）"
        user_msg = (
            f"【是否属于知识库外无答案题】：{'是（系统应当拒答）' if is_unanswerable else '否（知识库内有明确答案）'}\n"
            f"【用户问题】：{question}\n"
            f"【标准参考答案 Ground Truth】：{ground_truth}\n"
            f"【检索到的上下文（Top-5）】：\n{ctx_block}\n\n"
            f"【系统生成回答】：\n{answer}\n\n"
            "请严格输出 JSON 打分："
        )
        raw = self.llm.chat(
            messages=[
                {"role": "system", "content": JUDGE_SYSTEM_PROMPT},
                {"role": "user", "content": user_msg},
            ],
            temperature=0.0,
            max_tokens=2048,
        )
        parsed = _extract_json_object(raw)
        return RagasScores(
            context_precision=_clamp(parsed.get("context_precision", 0.0)),
            context_recall=_clamp(parsed.get("context_recall", 0.0)),
            faithfulness=_clamp(parsed.get("faithfulness", 0.0)),
            response_relevancy=_clamp(parsed.get("response_relevancy", 0.0)),
            judge_model=self.model_name,
            raw_reason=str(parsed.get("reason", ""))[:120],
        )


def _extract_json_object(raw: str) -> dict[str, Any]:
    cleaned = raw.strip()
    if "```" in cleaned:
        cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", cleaned, flags=re.S).strip()
    match = re.search(r"\{.*\}", cleaned, flags=re.S)
    if not match:
        return {}
    try:
        return json.loads(match.group(0))
    except json.JSONDecodeError:
        return {}


def _clamp(value: Any) -> float:
    try:
        v = float(value)
    except (TypeError, ValueError):
        return 0.0
    return round(max(0.0, min(1.0, v)), 4)
