"""闭环反馈学习、高频问题聚类与语料优化建议单元测试。"""

from __future__ import annotations

from unittest.mock import MagicMock

from kb_qa.analytics.optimizer import KnowledgeOptimizer, analyze_logs_and_corpus, normalize_question
from kb_qa.config import Settings


def test_normalize_question_strips_context_and_punctuation() -> None:
    q1 = "[近期对话:问:你好] 当前问题:运营角色权限是什么？！"
    q2 = "运营角色权限是什么"
    assert normalize_question(q1) == normalize_question(q2) == "运营角色权限是什么"


def test_analyze_logs_and_corpus_extracts_hot_gaps_and_suggestions() -> None:
    logs = [
        {"id": 1, "kb_ids": [1], "question": "如何申请退款？", "answer": "暂无法确认", "is_refused": True, "top_score": 0.35, "latency_ms": 900, "feedback": -1, "feedback_note": "缺少退款流程", "resolved_status": "open", "created_at": "2026-12-03T01:00:00Z"},
        {"id": 2, "kb_ids": [1], "question": "如何申请退款", "answer": "暂无法确认", "is_refused": True, "top_score": 0.38, "latency_ms": 800, "feedback": 0, "feedback_note": "", "resolved_status": "open", "created_at": "2026-12-03T02:00:00Z"},
        {"id": 3, "kb_ids": [1], "question": "系统要求是什么？", "answer": "8GB内存[1]", "is_refused": False, "top_score": 0.91, "latency_ms": 2100, "feedback": 1, "feedback_note": "", "resolved_status": "open", "created_at": "2026-12-03T03:00:00Z"},
    ]
    corpus_diag = {
        "documents": [
            {"id": 1, "kb_id": 1, "filename": "scan.pdf", "file_hash": "abc", "status": "completed", "chunk_count": 0, "no_heading_chunks": 0},
            {"id": 2, "kb_id": 1, "filename": "dup1.pdf", "file_hash": "h1", "status": "completed", "chunk_count": 12, "no_heading_chunks": 12},
            {"id": 3, "kb_id": 1, "filename": "dup2.pdf", "file_hash": "h1", "status": "completed", "chunk_count": 12, "no_heading_chunks": 0},
        ]
    }
    res = analyze_logs_and_corpus(logs, corpus_diag)
    assert res["summary"]["total_queries"] == 3
    assert res["summary"]["open_gaps"] == 1
    assert res["summary"]["duplicate_docs"] == 1
    assert res["hot_questions"][0]["ask_count"] == 2
    assert res["knowledge_gaps"][0]["log_ids"] == [1, 2]
    cats = {s["category"] for s in res["suggestions"]}
    assert {"知识盲区补全", "文档解析修复", "分块结构优化", "语料冗余清理"}.issubset(cats)


def test_learn_faq_embeds_and_marks_resolved() -> None:
    repo = MagicMock()
    repo.append_faq_chunk.return_value = {"doc_id": 9, "parent_id": 10, "child_id": 11, "page_no": 1}
    repo.mark_qa_resolved.return_value = 2
    emb = MagicMock()
    emb.embed_query.return_value = [0.1] * 1024
    retrieval = MagicMock()
    retrieval.embedding_provider = emb
    llm = MagicMock()

    opt = KnowledgeOptimizer(Settings(), repo, retrieval, embedding_provider=emb, llm_provider=llm)
    out = opt.learn_faq(kb_id=1, question="如何申请退款？", standard_answer="7天内联系客服处理。", log_ids=[1, 2])
    assert out["learned"] is True
    assert out["resolved_logs"] == 2
    repo.append_faq_chunk.assert_called_once()
    repo.mark_qa_resolved.assert_called_once_with([1, 2], status="faq_added")
