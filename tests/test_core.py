"""核心单元测试：验证多粒度分块、RRF 倒数排名融合、父块去重溯源及拒答逻辑。"""

from __future__ import annotations

from huida.db.repository import CandidateChunk
from huida.generation.chat import build_citation_context, build_qa_messages
from huida.ingestion.chunker import chunk_pages, recursive_split_text
from huida.ingestion.parser import (
    ParsedPage,
    normalize_chinese_headings,
    should_route_page_to_ocr,
    strip_repeated_headers_footers,
)
from huida.retrieval.engine import diversify_by_document, rrf_fuse


def test_recursive_split_respects_size_and_overlap() -> None:
    text = "第一段关于企业知识库检索增强生成的核心背景介绍。" * 40
    chunks = recursive_split_text(text, chunk_size=200, chunk_overlap=40)
    assert len(chunks) >= 3
    assert all(len(c) <= 220 for c in chunks)


def test_markdown_parent_child_preserves_heading_and_pages() -> None:
    pages = [
        ParsedPage(
            page_no=1,
            markdown="# 第一章 系统概述\n\n## 1.1 建设背景\n企业内部文档分散在多个系统中，检索效率低下。\n",
        ),
        ParsedPage(
            page_no=2,
            markdown="## 1.2 核心目标\n引入混合检索与重排序，降低大模型幻觉并支持引用溯源。\n",
        ),
    ]
    res = chunk_pages(pages, strategy="parent_child", parent_chunk_size=500, child_chunk_size=120)
    assert len(res.parents) == 2
    assert res.parents[0].heading_path == "第一章 系统概述 > 1.1 建设背景"
    assert res.parents[1].heading_path == "第一章 系统概述 > 1.2 核心目标"
    assert res.children[-1].page_no == 2
    assert "第一章 系统概述 > 1.2 核心目标" in res.children[-1].search_text


def test_rrf_fuse_boosts_dual_hit_candidate() -> None:
    def _mk(cid: int, *, dense: float | None = None, bm25: float | None = None) -> CandidateChunk:
        return CandidateChunk(
            chunk_id=cid,
            parent_id=cid,
            doc_id=1,
            kb_id=1,
            filename="manual.pdf",
            page_no=1,
            heading_path="测试",
            content=f"content-{cid}",
            contextual_prefix="",
            parent_content=f"parent-{cid}",
            dense_score=dense,
            bm25_score=bm25,
        )

    dense_list = [_mk(1, dense=0.92), _mk(2, dense=0.88), _mk(3, dense=0.80)]
    bm25_list = [_mk(2, bm25=12.5), _mk(4, bm25=10.1)]

    fused = rrf_fuse(dense_list, bm25_list, rrf_k=60, top_k=5)
    # chunk 2 在两路都命中（dense #2 + bm25 #1），RRF 分数应跃升第 1
    assert fused[0].chunk_id == 2
    assert fused[0].dense_rank == 2
    assert fused[0].bm25_rank == 1
    expected = (1.0 / (60 + 2)) + (1.0 / (60 + 1))
    assert abs((fused[0].rrf_score or 0.0) - expected) < 1e-9


def test_citation_carries_source_url() -> None:
    cand = CandidateChunk(
        chunk_id=1,
        parent_id=1,
        doc_id=1,
        kb_id=1,
        filename="ARCHITECTURE.md",
        page_no=1,
        heading_path="架构",
        content="content",
        contextual_prefix="",
        parent_content="parent",
        source_url="https://harness.owenyuan.dev/docs.html",
    )
    _, citations = build_citation_context([cand])
    assert citations[0]["source_url"] == "https://harness.owenyuan.dev/docs.html"


def test_build_citation_context_deduplicates_parent_chunks() -> None:
    c1 = CandidateChunk(
        chunk_id=10,
        parent_id=100,
        doc_id=1,
        kb_id=1,
        filename="whitepaper.pdf",
        page_no=5,
        heading_path="第三章",
        content="子块 A",
        contextual_prefix="",
        parent_content="完整的父段落内容 ABC",
        rerank_score=0.91,
    )
    c2 = CandidateChunk(
        chunk_id=11,
        parent_id=100,
        doc_id=1,
        kb_id=1,
        filename="whitepaper.pdf",
        page_no=5,
        heading_path="第三章",
        content="子块 B",
        contextual_prefix="",
        parent_content="完整的父段落内容 ABC",
        rerank_score=0.85,
    )
    ctx, citations = build_citation_context([c1, c2], use_parent_context=True)
    assert len(citations) == 1
    assert citations[0]["ref_index"] == 1
    assert "[1] 来源：whitepaper.pdf（第 5 页｜第三章）" in ctx
    assert "完整的父段落内容 ABC" in ctx

    msgs = build_qa_messages("核心结论是什么？", ctx)
    assert len(msgs) == 2
    assert "核心结论是什么？" in msgs[1]["content"]


def test_smart_auto_page_routing_and_header_stripping() -> None:
    # 扫描页（0 字符）必须路由至视觉 OCR
    assert should_route_page_to_ocr("", image_count=1) is True
    # 纯文本密集页应直接 PyMuPDF 秒抽
    assert should_route_page_to_ocr("企业知识库检索增强生成系统核心技术研究。" * 20, image_count=0) is False
    # 跨页高频页眉清洗
    pages = [
        ParsedPage(page_no=i, markdown=f"人工智能白皮书（2022年）\n第 {i} 页正文内容。\n版权所有")
        for i in range(1, 7)
    ]
    cleaned = strip_repeated_headers_footers(pages)
    assert all("人工智能白皮书" not in p.markdown for p in cleaned)
    assert all("版权所有" not in p.markdown for p in cleaned)
    assert all("正文内容" in p.markdown for p in cleaned)


def test_normalize_chinese_headings_and_doc_diversity() -> None:
    raw = "一、人工智能发展概述\n（一）全球战略升级\n正文内容包含完整句号。\n一、目录项 ...... 1"
    norm = normalize_chinese_headings(raw)
    assert "# 一、人工智能发展概述" in norm
    assert "## （一）全球战略升级" in norm
    assert "# 一、目录项" not in norm

    def _c(cid: int, doc_id: int, score: float) -> CandidateChunk:
        return CandidateChunk(
            chunk_id=cid,
            parent_id=cid,
            doc_id=doc_id,
            kb_id=1,
            filename=f"doc_{doc_id}.pdf",
            page_no=1,
            heading_path="",
            content=f"text-{cid}",
            contextual_prefix="",
            parent_content=f"parent-{cid}",
            rerank_score=score,
        )

    cands = [_c(1, 1, 0.95), _c(2, 1, 0.92), _c(3, 1, 0.90), _c(4, 1, 0.88), _c(5, 2, 0.85)]
    div = diversify_by_document(cands, top_n=4, max_per_doc=2)
    doc_ids = [c.doc_id for c in div]
    # 限制单文档最多 2 条时，doc_2 必须被提拔进入 Top-4，解决跨文档对比漏召回（如 Q32）
    assert 2 in doc_ids
    assert len(div) == 4
