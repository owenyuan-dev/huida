"""系统审查加固专项测试：安全校验、费用门控、重试容错、流式异常事件与并发/去重优化。"""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient

from huida.api.main import create_app, state
from huida.channels.base import ChannelSessionMemory
from huida.channels.wechat_mp import build_wechat_text_reply_xml, build_wechat_transfer_customer_service_xml
from huida.channels.wecom import _pkcs7_unpad
from huida.config import Settings, get_settings
from huida.db.repository import CandidateChunk
from huida.generation.chat import ChatService, build_citation_context
from huida.ingestion.chunker import split_markdown_aware
from huida.ingestion.parser import normalize_chinese_headings
from huida.providers.embedding import EmbeddingProvider
from huida.providers.retry import retry_on_transient
from huida.retrieval.engine import RetrievalDebugTrace, diversify_by_document


def test_retry_on_transient_retries_rate_limit_and_fails_fast_on_400() -> None:
    class FakeRateLimitError(Exception):
        status_code = 429

    class FakeBadRequestError(Exception):
        status_code = 400

    attempts = {"n": 0}

    def _flaky() -> str:
        attempts["n"] += 1
        if attempts["n"] < 3:
            raise FakeRateLimitError("rate limited")
        return "ok"

    assert retry_on_transient(_flaky, max_attempts=3, base_delay=0.001) == "ok"
    assert attempts["n"] == 3

    bad_attempts = {"n": 0}

    def _bad() -> str:
        bad_attempts["n"] += 1
        raise FakeBadRequestError("bad request")

    with pytest.raises(FakeBadRequestError):
        retry_on_transient(_bad, max_attempts=3, base_delay=0.001)
    assert bad_attempts["n"] == 1


def test_semantic_cache_gating_and_stream_error_event() -> None:
    embed = MagicMock()
    embed.embed_query.return_value = [0.1] * 4

    retrieval = MagicMock()
    retrieval.embedding_provider = embed
    retrieval.llm_provider = None
    retrieval.retrieve.return_value = RetrievalDebugTrace(
        query="q",
        retrieval_mode="bm25",
        use_rerank=True,
        bm25_backend="python_jieba",
        final_candidates=[
            CandidateChunk(
                chunk_id=1,
                parent_id=1,
                doc_id=1,
                kb_id=1,
                filename="a.pdf",
                page_no=1,
                heading_path="",
                content="答案片段",
                contextual_prefix="",
                parent_content="答案父块",
                rerank_score=0.9,
            )
        ],
        top_score=0.9,
        is_refused=False,
        query_vec=[0.1] * 4,
    )

    repo = MagicMock()
    repo.bm25_backend = "python_jieba"
    repo.has_semantic_cache_entries.return_value = False
    repo.save_qa_log.return_value = 42

    llm = MagicMock()
    llm.model = "mock-llm"
    llm.chat.return_value = "回答 [1]"

    svc = ChatService(Settings(), repo=repo, retrieval_engine=retrieval, llm_provider=llm)

    # 1. 空缓存表不应触发额外的 embed_query 调用（且复用 retrieve 计算的 query_vec 写入缓存）
    svc.answer(question="如何部署？", kb_ids=[1], use_semantic_cache=True, retrieval_mode="hybrid")
    assert embed.embed_query.call_count == 0
    repo.save_semantic_cache.assert_called_once()
    repo.save_semantic_cache.reset_mock()

    # 2. 带会话上下文前缀的问题应跳过语义缓存命中/写入
    repo.has_semantic_cache_entries.return_value = True
    svc.answer(
        question="[业务上下文: 订单=123] 当前问题:运费多少？",
        kb_ids=[1],
        use_semantic_cache=True,
        retrieval_mode="hybrid",
    )
    assert embed.embed_query.call_count == 0
    repo.save_semantic_cache.assert_not_called()

    # 3. 流式生成异常时必须输出 event: error 事件而非静默断流
    def _boom(**_kwargs):
        raise RuntimeError("upstream_timeout")
        yield ""  # pragma: no cover

    llm.stream_chat.side_effect = _boom
    events = list(svc.stream_answer(question="如何部署？", kb_ids=[1], use_semantic_cache=False))
    assert any(
        ev.startswith("event: error\n") and "CHAT_STREAM_ERROR" in ev and "upstream_timeout" not in ev
        for ev in events
    )


def test_build_citation_context_respects_max_context_chars() -> None:
    cands = [
        CandidateChunk(
            chunk_id=i,
            parent_id=i,
            doc_id=1,
            kb_id=1,
            filename="big.pdf",
            page_no=i,
            heading_path="",
            content=f"snippet-{i}",
            contextual_prefix="",
            parent_content="A" * 500,
            rerank_score=0.9,
        )
        for i in range(1, 6)
    ]
    ctx, citations = build_citation_context(cands, use_parent_context=True, max_context_chars=900)
    assert len(citations) == 2
    assert len(ctx) < 1200


def test_embedding_provider_deduplicates_identical_texts() -> None:
    provider = EmbeddingProvider(Settings())
    calls: list[list[str]] = []

    def _fake_create(*, model: str, input: list[str], dimensions: int):
        calls.append(list(input))
        items = [MagicMock(index=i, embedding=[float(len(txt))] * 4) for i, txt in enumerate(input)]
        return MagicMock(data=items)

    provider._client = MagicMock()
    provider._client.embeddings.create.side_effect = _fake_create

    vecs = provider.embed_texts(["重复片段", "唯一片段", "重复片段", "   "])
    assert len(vecs) == 4
    assert vecs[0] == vecs[2]
    assert len(calls) == 1
    assert calls[0] == ["重复片段", "唯一片段", " "]


def test_split_markdown_aware_preserves_table_headers_and_rows() -> None:
    tbl = "\n".join(
        [
            "| 故障码 | 等级 | 处置建议 |",
            "| --- | --- | --- |",
            "| ERR-101 | P1 | 检查数据库连接池活跃连接数并确认 psycopg_pool 超时配置与 Worker 状态 |",
            "| ERR-205 | P2 | 检查百炼 OCR API 额度并降低并发 ocr_workers 至 2 后重试页面解析 |",
            "| ERR-402 | P1 | 检查设备供电与 RS-485 通信指示灯状态并重插端子或升级固件至 V2.3 |",
        ]
    )
    chunks = split_markdown_aware(tbl, chunk_size=160, chunk_overlap=30)
    assert len(chunks) >= 2
    assert all("| 故障码 | 等级 | 处置建议 |" in c for c in chunks)
    assert all("| --- | --- | --- |" in c for c in chunks)
    assert any("ERR-402" in c and "V2.3" in c for c in chunks)


def test_diversify_by_document_deduplicates_parents_before_doc_quota() -> None:
    def _mk(cid: int, pid: int, doc_id: int, score: float) -> CandidateChunk:
        return CandidateChunk(
            chunk_id=cid,
            parent_id=pid,
            doc_id=doc_id,
            kb_id=1,
            filename=f"doc_{doc_id}.xlsx",
            page_no=1,
            heading_path="",
            content=f"c-{cid}",
            contextual_prefix="",
            parent_content=f"p-{pid}",
            rerank_score=score,
        )

    cands = [
        _mk(1, 100, 1, 0.95),
        _mk(2, 100, 1, 0.90),  # 同父块 100，应去重而不占用 doc_1 配额
        _mk(3, 101, 1, 0.85),
        _mk(4, 200, 2, 0.80),
        _mk(5, 102, 1, 0.75),  # 仍应有配额保留 parent 102
    ]
    out = diversify_by_document(cands, top_n=4, max_per_doc=3, deduplicate_parents=True)
    assert [c.parent_id for c in out] == [100, 101, 200, 102]


def test_channel_session_memory_bounded_eviction() -> None:
    mem = ChannelSessionMemory(max_turns=2, ttl_seconds=600, max_sessions=4)
    for i in range(6):
        mem.append_turn(f"s_{i}", f"问题{i}", f"回答{i}")
    assert len(mem._sessions) <= 4
    assert mem.get_history_summary("s_5") != ""


def test_heading_regex_and_channel_security_hardening() -> None:
    norm = normalize_chinese_headings("1.1 2026年规划目标\n1.1.1 2026年Q1任务\n正文描述。")
    assert "## 1.1 2026年规划目标" in norm
    assert "### 1.1.1 2026年Q1任务" in norm

    # 完整 PKCS7 padding 校验：字节不一致必须报错
    with pytest.raises(ValueError):
        _pkcs7_unpad(b"abcdef\x01\x03", block_size=8)

    # XML CDATA 逃逸防护
    xml_txt = build_wechat_text_reply_xml("u1]]>bad", "from1", "hello]]>world")
    assert "u1]]]]><![CDATA[>bad" in xml_txt
    xml_tr = build_wechat_transfer_customer_service_xml("u1]]>bad", "from1")
    assert "u1]]]]><![CDATA[>bad" in xml_tr


def test_api_admin_key_and_upload_size_guard(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ADMIN_API_KEY", "secret-admin-key")
    monkeypatch.setenv("WIDGET_API_KEY", "secret-widget-key")
    monkeypatch.setenv("MAX_UPLOAD_SIZE_MB", "1")
    get_settings.cache_clear()

    try:
        app = create_app()
        fake_repo = MagicMock()
        fake_repo.list_qa_logs.return_value = []
        fake_repo.knowledge_base_exists.return_value = True
        fake_repo.find_document_by_hash.return_value = None
        state.repo = fake_repo

        client = TestClient(app)

        # 未携带 admin key 访问管理接口应被 401 拒绝
        assert client.get("/api/v1/logs").status_code == 401
        assert client.get("/api/v1/logs", headers={"X-Admin-Key": "secret-admin-key"}).status_code == 200

        # 超出 max_upload_size_mb (1MB) 应返回 413
        oversized = b"x" * (1024 * 1024 + 64)
        resp = client.post(
            "/api/v1/documents/upload",
            headers={"X-Admin-Key": "secret-admin-key"},
            files={"file": ("../../evil.txt", oversized, "text/plain")},
            data={"kb_id": "1"},
        )
        assert resp.status_code == 413
    finally:
        get_settings.cache_clear()
