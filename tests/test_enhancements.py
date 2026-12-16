"""系统三大增强特性单元测试：跨页表头继承、Word/Excel解析、查询改写拆解、多路RRF与语义缓存。"""

from __future__ import annotations

from pathlib import Path

import docx as python_docx
import openpyxl

from huida.config import Settings
from huida.db.repository import CandidateChunk
from huida.generation.chat import ChatService
from huida.ingestion.parser import ParsedPage, inherit_cross_page_table_headers, parse_document
from huida.retrieval.engine import RetrievalDebugTrace, rrf_fuse_lists
from huida.retrieval.query_rewriter import needs_query_rewrite, rewrite_and_decompose_query


def test_cross_page_table_header_inheritance() -> None:
    pages = [
        ParsedPage(
            page_no=1,
            markdown="# 权限矩阵\n\n| 角色 | 知识库 | 会话记录 |\n| --- | --- | --- |\n| 管理员 | 增删改查 | 全部可见 |",
        ),
        ParsedPage(
            page_no=2,
            markdown="| 运营 | 新增与查询 | 本组可见 |\n| 客服 | 只读 | 仅本人 |",
        ),
        ParsedPage(
            page_no=3,
            markdown="普通正文段落，不再续表。",
        ),
    ]
    out = inherit_cross_page_table_headers(pages)
    assert "[续表]" in out[1].markdown
    assert "| 角色 | 知识库 | 会话记录 |" in out[1].markdown
    assert "| 运营 | 新增与查询 | 本组可见 |" in out[1].markdown
    assert "[续表]" not in out[2].markdown


def test_parse_docx_and_xlsx(tmp_path: Path) -> None:
    docx_path = tmp_path / "manual.docx"
    doc = python_docx.Document()
    doc.add_heading("一、系统部署要求", level=1)
    doc.add_paragraph("生产环境建议使用 PostgreSQL 16 与 ParadeDB。")
    tbl = doc.add_table(rows=2, cols=2)
    tbl.rows[0].cells[0].text = "组件"
    tbl.rows[0].cells[1].text = "最低规格"
    tbl.rows[1].cells[0].text = "数据库"
    tbl.rows[1].cells[1].text = "8GB 内存"
    doc.save(str(docx_path))

    docx_pages = parse_document(docx_path)
    assert len(docx_pages) == 1
    assert "# 一、系统部署要求" in docx_pages[0].markdown
    assert "| 组件 | 最低规格 |" in docx_pages[0].markdown
    assert "| 数据库 | 8GB 内存 |" in docx_pages[0].markdown

    xlsx_path = tmp_path / "sla.xlsx"
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "故障SLA"
    ws.append(["错误码", "等级", "响应时限"])
    ws.append(["ERR-402", "P1", "15分钟"])
    wb.save(str(xlsx_path))
    wb.close()

    xlsx_pages = parse_document(xlsx_path)
    assert len(xlsx_pages) == 1
    assert "# 故障SLA" in xlsx_pages[0].markdown
    assert "| 错误码 | 等级 | 响应时限 |" in xlsx_pages[0].markdown
    assert "| ERR-402 | P1 | 15分钟 |" in xlsx_pages[0].markdown


def test_query_rewriter_gating_and_rrf() -> None:
    assert needs_query_rewrite("ERR-402是什么故障") is False
    assert needs_query_rewrite("[上一轮问:运营权限] 当前问题:客服角色呢？") is True
    assert needs_query_rewrite("请对比分析运营角色和客服角色在权限配置上的区别") is True

    class FakeLLM:
        model = "fake-llm"

        def __init__(self) -> None:
            self.calls = 0

        def chat(self, messages, temperature=0.0, max_tokens=256):
            self.calls += 1
            return '{"standalone": "运营角色和客服角色的权限区别", "sub_queries": ["运营角色权限", "客服角色权限"]}'

    llm = FakeLLM()
    simple = rewrite_and_decompose_query("ERR-402怎么排查", llm)
    assert simple.rewritten is False
    assert llm.calls == 0

    decomposed = rewrite_and_decompose_query("请对比分析运营角色和客服角色在权限配置上的区别", llm)
    assert llm.calls == 1
    assert decomposed.rewritten is True
    assert decomposed.sub_queries == ["运营角色权限", "客服角色权限"]

    c1 = CandidateChunk(
        chunk_id=1,
        parent_id=10,
        doc_id=1,
        kb_id=1,
        filename="a.pdf",
        page_no=1,
        heading_path="",
        content="运营",
        contextual_prefix="",
        parent_content="运营",
        dense_score=0.9,
    )
    c2 = CandidateChunk(
        chunk_id=2,
        parent_id=20,
        doc_id=1,
        kb_id=1,
        filename="a.pdf",
        page_no=2,
        heading_path="",
        content="客服",
        contextual_prefix="",
        parent_content="客服",
        bm25_score=5.2,
    )
    fused = rrf_fuse_lists([("dense", [c1]), ("bm25", [c2, c1])], top_k=5)
    assert [c.chunk_id for c in fused] == [1, 2]


def test_semantic_cache_hit_and_miss_flow() -> None:
    class FakeEmbed:
        def embed_query(self, text: str) -> list[float]:
            return [0.1, 0.2, 0.3]

    class FakeLLM:
        model = "fake-chat-model"

        def __init__(self) -> None:
            self.calls = 0

        def chat(self, messages, temperature=0.1, max_tokens=1024):
            self.calls += 1
            return "运营可新增与查询知识库 [1]。"

    class FakeRetrieval:
        def __init__(self) -> None:
            self.embedding_provider = FakeEmbed()
            self.llm_provider = None
            self.calls = 0
            self.last_kwargs: dict[str, object] = {}

        def retrieve(self, **kwargs):
            self.calls += 1
            self.last_kwargs = kwargs
            cand = CandidateChunk(
                chunk_id=11,
                parent_id=101,
                doc_id=1,
                kb_id=1,
                filename="manual.pdf",
                page_no=2,
                heading_path="权限矩阵",
                content="运营：新增与查询",
                contextual_prefix="",
                parent_content="运营：新增与查询",
                rerank_score=0.88,
            )
            return RetrievalDebugTrace(
                query=kwargs["query"],
                retrieval_mode="hybrid",
                use_rerank=True,
                bm25_backend="paradedb_modern",
                final_candidates=[cand],
                top_score=0.88,
                is_refused=False,
                timings_ms={"dense_ms": 5, "bm25_ms": 8, "rerank_ms": 20},
            )

    class FakeRepo:
        def __init__(self) -> None:
            self.cached: dict | None = None
            self.logs: list[dict] = []

        def lookup_semantic_cache(self, *, kb_ids, query_vec, min_similarity=0.96):
            return self.cached

        def save_semantic_cache(self, **kwargs):
            self.cached = {
                "cache_id": 1,
                "question": kwargs["question"],
                "answer": kwargs["answer"],
                "citations": kwargs["citations"],
                "top_score": kwargs["top_score"],
                "model": kwargs["model"],
                "similarity": 0.992,
            }

        def save_qa_log(self, **kwargs):
            self.logs.append(kwargs)
            return len(self.logs)

    repo = FakeRepo()
    retrieval = FakeRetrieval()
    llm = FakeLLM()
    svc = ChatService(Settings(), repo=repo, retrieval_engine=retrieval, llm_provider=llm)

    res1 = svc.answer(question="运营角色权限是什么？", kb_ids=[1], use_semantic_cache=True)
    assert res1["cache_hit"] is False
    assert retrieval.calls == 1
    assert llm.calls == 1
    assert repo.cached is not None

    res2 = svc.answer(question="运营角色有什么权限？", kb_ids=[1], use_semantic_cache=True)
    assert res2["cache_hit"] is True

    assert res2["cache_similarity"] == 0.992
    assert res2["answer"] == "运营可新增与查询知识库 [1]。"
    assert retrieval.calls == 1
    assert llm.calls == 1

    svc.answer(
        question="运营角色有什么权限？",
        kb_ids=[1],
        use_semantic_cache=False,
        allowed_departments=["rd_dept"],
    )
    assert retrieval.last_kwargs["allowed_departments"] == ["rd_dept"]


def test_semantic_cache_key_is_scoped_by_department() -> None:
    from huida.db.repository import DatabaseRepository

    rd = DatabaseRepository._kb_ids_cache_key([1], max_security_level=2, allowed_departments=["rd"])
    ops = DatabaseRepository._kb_ids_cache_key([1], max_security_level=2, allowed_departments=["ops"])
    admin = DatabaseRepository._kb_ids_cache_key([1], max_security_level=2, allowed_departments=["*"])
    assert rd != ops
    assert "dept=rd" in rd
    assert "dept=" not in admin
