"""T1.6 单测：内网 local_openai 路由、RAG 密级前置硬过滤、X-Request-ID 与脱敏日志校验。"""

from __future__ import annotations

import json

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from huida.api.main import create_app
from huida.api.middleware import resolve_max_security_level, verify_internal_token
from huida.config import Settings
from huida.db.repository import CandidateChunk, DatabaseRepository
from huida.observability.logging import format_structured_log, sanitize_log_payload
from huida.retrieval.engine import RetrievalEngine


def test_local_openai_provider_routing_works_without_cloud_keys() -> None:
    s = Settings(
        _env_file=None,
        llm_provider="local_openai",
        embedding_provider="local_openai",
        rerank_provider="local_openai",
        ocr_provider="local_openai",
        local_openai_base_url="http://127.0.0.1:11434/v1/",
        local_openai_llm_model="qwen2.5:14b",
        local_openai_embedding_model="bge-m3",
        local_openai_rerank_url="http://127.0.0.1:8085/rerank",
        local_openai_rerank_model="bge-reranker-v2-m3",
        local_openai_ocr_model="qwen2.5vl:7b",
        ark_api_key="",
        dashscope_api_key="",
        zhipu_api_key="",
        deepseek_api_key="",
    )
    llm_key, llm_url, llm_model = s.get_llm_config()
    assert llm_key == "local-no-key"
    assert llm_url == "http://127.0.0.1:11434/v1"
    assert llm_model == "qwen2.5:14b"

    _, emb_url, emb_model = s.get_embedding_config()
    assert emb_url == "http://127.0.0.1:11434/v1"
    assert emb_model == "bge-m3"

    _, rr_url, rr_model, rr_provider = s.get_rerank_config()
    assert rr_provider == "local_openai"
    assert rr_url == "http://127.0.0.1:8085/rerank"
    assert rr_model == "bge-reranker-v2-m3"

    _, ocr_url, ocr_model = s.get_ocr_config()
    assert ocr_url == "http://127.0.0.1:11434/v1"
    assert ocr_model == "qwen2.5vl:7b"


def test_structured_log_redacts_sensitive_credentials() -> None:
    payload = sanitize_log_payload(
        {
            "authorization": "Bearer secret-jwt",
            "X-Admin-Key": "super-secret",
            "nested": {"api_key": "sk-12345", "safe": "ok"},
            "method": "POST",
        }
    )
    assert payload["authorization"] == "***REDACTED***"
    assert payload["X-Admin-Key"] == "***REDACTED***"
    assert payload["nested"]["api_key"] == "***REDACTED***"
    assert payload["nested"]["safe"] == "ok"

    raw = format_structured_log("test_event", request_id="req-99", internal_token="tok-xyz", status=200)
    parsed = json.loads(raw)
    assert parsed["request_id"] == "req-99"
    assert parsed["internal_token"] == "***REDACTED***"
    assert parsed["status"] == 200


def test_internal_token_and_security_level_resolution() -> None:
    s = Settings(internal_api_token="prod-secret-token")

    with pytest.raises(HTTPException) as exc:
        verify_internal_token("wrong-token", s)
    assert exc.value.status_code == 401

    verify_internal_token("prod-secret-token", s)

    # 携带合法内部签名时，采信 Java 网关派生的 X-Max-Security-Level（覆盖请求体试图越权的 level=3）
    assert (
        resolve_max_security_level(
            body_level=3,
            header_level="1",
            internal_token="prod-secret-token",
            settings=s,
        )
        == 1
    )

    # 伪造内部签名时，Fail-Closed 强制钳制为公开密级 1（绝不采信 body_level=3 或返回 None）
    assert (
        resolve_max_security_level(
            body_level=3,
            header_level="3",
            internal_token="forged",
            settings=s,
        )
        == 1
    )
    assert (
        resolve_max_security_level(
            body_level=None,
            header_level=None,
            internal_token=None,
            settings=s,
        )
        == 1
    )


def test_semantic_cache_key_isolates_security_levels() -> None:
    k_pub = DatabaseRepository._kb_ids_cache_key([2, 1], max_security_level=1)
    k_int = DatabaseRepository._kb_ids_cache_key([1, 2], max_security_level=2)
    k_legacy = DatabaseRepository._kb_ids_cache_key([1, 2])
    assert k_pub == "1,2:sec1"
    assert k_int == "1,2:sec2"
    assert k_legacy == "1,2"
    assert k_pub != k_int != k_legacy


def test_retrieval_engine_forwards_max_security_level_to_dense_and_bm25() -> None:
    seen_levels: list[tuple[str, int | None]] = []

    class _FakeRepo:
        bm25_backend = "python_jieba"

        def search_dense(
            self,
            _vec: list[float],
            kb_ids: list[int] | None,
            top_k: int = 20,
            max_security_level: int | None = None,
        ) -> list[CandidateChunk]:
            seen_levels.append(("dense", max_security_level))
            return [
                CandidateChunk(
                    chunk_id=1,
                    parent_id=1,
                    doc_id=1,
                    kb_id=1,
                    filename="public_policy.md",
                    page_no=1,
                    heading_path="总则",
                    content="公开制度正文",
                    contextual_prefix="",
                    parent_content="公开制度完整父块",
                    dense_rank=1,
                    dense_score=0.92,
                )
            ]

        def search_bm25(
            self,
            _query: str,
            kb_ids: list[int] | None,
            top_k: int = 20,
            max_security_level: int | None = None,
        ) -> list[CandidateChunk]:
            seen_levels.append(("bm25", max_security_level))
            return []

    class _FakeEmbed:
        def embed_texts(self, texts: list[str]) -> list[list[float]]:
            return [[0.1] * 4 for _ in texts]

    engine = RetrievalEngine(
        settings=Settings(),
        repo=_FakeRepo(),  # type: ignore[arg-type]
        embedding_provider=_FakeEmbed(),  # type: ignore[arg-type]
        rerank_provider=None,  # type: ignore[arg-type]
    )
    trace = engine.retrieve(
        "报销制度",
        kb_ids=[1],
        retrieval_mode="hybrid",
        use_rerank=False,
        max_security_level=1,
    )
    assert len(trace.final_candidates) == 1
    assert ("dense", 1) in seen_levels
    assert ("bm25", 1) in seen_levels


def test_request_context_middleware_echoes_and_generates_request_id() -> None:
    app = create_app()

    @app.get("/api/v1/_test_ping")
    def _ping() -> dict[str, str]:
        return {"ok": "yes"}

    client = TestClient(app, raise_server_exceptions=False)
    r1 = client.get("/api/v1/_test_ping", headers={"X-Request-ID": "trace-abc-123"})
    assert r1.status_code == 200
    assert r1.headers["X-Request-ID"] == "trace-abc-123"

    r2 = client.get("/api/v1/_test_ping")
    assert r2.status_code == 200
    assert len(r2.headers["X-Request-ID"]) >= 16

    # 非法注入字符的 X-Request-ID 必须被清洗替换为干净 UUID
    r3 = client.get("/api/v1/_test_ping", headers={"X-Request-ID": 'bad","injected":true'})
    assert r3.status_code == 200
    assert '"' not in r3.headers["X-Request-ID"]


def test_stream_answer_persists_semantic_cache_with_security_level() -> None:
    from huida.generation.chat import ChatService
    from huida.retrieval.engine import RetrievalDebugTrace

    saved_calls: list[dict[str, object]] = []

    class _FakeRepo:
        bm25_backend = "python_jieba"

        def has_semantic_cache_entries(self, kb_ids, max_security_level=None) -> bool:
            return False

        def save_semantic_cache(self, **kwargs) -> None:
            saved_calls.append(kwargs)

        def save_qa_log(self, **kwargs) -> int:
            return 1

    class _FakeRetrieval:
        llm_provider = None

        class embedding_provider:
            @staticmethod
            def embed_query(_q: str) -> list[float]:
                return [0.1, 0.2]

        def retrieve(self, **_kwargs) -> RetrievalDebugTrace:
            return RetrievalDebugTrace(
                query="薪资方案",
                retrieval_mode="hybrid",
                use_rerank=True,
                bm25_backend="python_jieba",
                final_candidates=[
                    CandidateChunk(
                        chunk_id=1,
                        parent_id=1,
                        doc_id=1,
                        kb_id=1,
                        filename="hr_secret.pdf",
                        page_no=1,
                        heading_path="薪酬",
                        content="机密内容",
                        contextual_prefix="",
                        parent_content="机密完整父块",
                        rerank_score=0.95,
                    )
                ],
                top_score=0.95,
                is_refused=False,
                query_vec=[0.1, 0.2],
            )

    class _FakeLLM:
        model = "fake-llm"

        def stream_chat(self, messages):
            yield "机密回答[1]"

    svc = ChatService(
        settings=Settings(),
        repo=_FakeRepo(),  # type: ignore[arg-type]
        retrieval_engine=_FakeRetrieval(),  # type: ignore[arg-type]
        llm_provider=_FakeLLM(),  # type: ignore[arg-type]
    )
    list(svc.stream_answer(question="薪资方案", kb_ids=[1], use_semantic_cache=True, max_security_level=3))
    assert len(saved_calls) == 1
    assert saved_calls[0]["max_security_level"] == 3


def test_documents_chunks_endpoint_requires_admin_or_internal_auth(monkeypatch: pytest.MonkeyPatch) -> None:
    from huida.api import helpers as helpers_mod
    from huida.api import main as main_mod

    monkeypatch.setattr(
        main_mod,
        "get_settings",
        lambda: Settings(admin_api_key="admin-secret", internal_api_token="internal-secret"),
    )
    def fake_settings() -> Settings:
        return Settings(admin_api_key="admin-secret", internal_api_token="internal-secret")

    monkeypatch.setattr(helpers_mod, "get_settings", fake_settings)
    app = create_app()
    client = TestClient(app, raise_server_exceptions=False)

    # 未携带任何凭据直读机密文档切片必须被 401 拦截
    resp = client.get("/api/v1/documents/1/chunks")
    assert resp.status_code == 401
