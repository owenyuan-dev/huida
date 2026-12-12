"""评测指标单元测试：确保 Recall@5 / MRR@5 / NDCG@5 / 拒答 F1 与 JSON 裁判解析准确无误。"""

from __future__ import annotations

from eval.metrics import (
    _extract_json_object,
    compute_ir_metrics,
    compute_refusal_f1,
    has_inline_citation,
    is_answer_refusal,
)


def test_compute_ir_metrics_exact_rank() -> None:
    citations = [
        {"filename": "other.pdf", "page_no": 1, "snippet": "无关片段", "parent_content": "无关片段"},
        {
            "filename": "scanned-product-manual.pdf",
            "page_no": 2,
            "snippet": "运营角色权限为本组可见",
            "parent_content": "运营角色权限表",
        },
    ]
    ir = compute_ir_metrics(
        citations,
        expected_doc="scanned-product-manual.pdf",
        expected_pages=[2],
        expected_keywords=["运营", "本组可见"],
        k=5,
    )
    assert ir.hit_at_k == 1.0
    assert ir.mrr_at_k == 0.5
    assert 0.6 < ir.ndcg_at_k < 0.65


def test_compute_refusal_f1_and_cues() -> None:
    assert is_answer_refusal("根据当前知识库检索到的资料，暂无法确认该问题的答案。", False)
    assert not is_answer_refusal("系统要求内存 8GB 以上 [1]。", False)
    assert has_inline_citation("系统要求内存 8GB 以上 [1]。")

    stats = compute_refusal_f1(
        [
            (True, True),
            (True, True),
            (False, False),
            (False, True),
        ]
    )
    # TP=2, FP=1, FN=0 => P=2/3, R=1.0, F1=0.8
    assert abs(stats["refusal_precision"] - 0.6667) < 1e-3
    assert stats["refusal_recall"] == 1.0
    assert stats["refusal_f1"] == 0.8


def test_extract_json_object_handles_markdown_fences() -> None:
    raw = '```json\n{"context_precision": 0.9, "faithfulness": 1.0, "reason": "准确"}\n```'
    parsed = _extract_json_object(raw)
    assert parsed["context_precision"] == 0.9
    assert parsed["faithfulness"] == 1.0
