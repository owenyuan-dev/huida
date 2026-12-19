"""确定性 Stub Provider 单测：可复现向量、词面重排、离线 LLM 与生产禁入门禁。"""

from __future__ import annotations

import asyncio
import math

import pytest

from huida.config import Settings
from huida.providers.embedding import EmbeddingProvider
from huida.providers.llm import LLMProvider
from huida.providers.reranker import RerankProvider
from huida.providers.stub import stub_embedding


def _cosine(a: list[float], b: list[float]) -> float:
    return sum(x * y for x, y in zip(a, b, strict=True))


def test_stub_embedding_is_deterministic_and_semantically_overlapping() -> None:
    doc = stub_embedding("公司员工考勤与法定年假制度规定")
    same = stub_embedding("公司员工考勤与法定年假制度规定")
    related = stub_embedding("员工年假与考勤制度")
    unrelated = stub_embedding("火星基地火箭采购预算")

    assert doc == same
    assert math.isclose(sum(value * value for value in doc), 1.0, rel_tol=1e-6)
    assert _cosine(doc, related) > _cosine(doc, unrelated)


def test_stub_embedding_provider_matches_direct_function() -> None:
    settings = Settings(embedding_provider="stub", embedding_dimensions=256)
    provider = EmbeddingProvider(settings)
    vectors = provider.embed_texts(["企业私有化部署", "企业私有化部署"], deduplicate=True)
    assert len(vectors) == 2
    assert vectors[0] == vectors[1] == stub_embedding("企业私有化部署", 256)


def test_stub_rerank_puts_relevant_document_first_and_scores_irrelevant_low() -> None:
    settings = Settings(rerank_provider="stub")
    provider = RerankProvider(settings)
    docs = [
        "火星基地建设计划与火箭采购预算",
        "售后退款制度规定单笔满 200 元必须人工审批",
        "员工考勤与法定年假制度",
    ]
    ranked = provider.rerank("售后退款 200 元审批制度", docs, top_n=3)
    assert ranked[0].index == 1
    assert ranked[0].relevance_score >= 0.58
    assert ranked[-1].relevance_score < 0.58


def test_stub_llm_is_deterministic_for_sync_and_streaming() -> None:
    settings = Settings(llm_provider="stub")
    provider = LLMProvider(settings)
    messages = [{"role": "user", "content": "请介绍退款制度"}]
    answer = provider.chat(messages)
    assert answer == provider.chat(messages)
    assert "Stub 模型" in answer
    streamed = "".join(provider.stream_chat(messages))
    assert streamed == answer

    async def _collect() -> str:
        chunks = [chunk async for chunk in provider.async_stream_chat(messages)]
        return "".join(chunks)

    assert asyncio.run(_collect()) == answer


def test_stub_provider_is_forbidden_in_production() -> None:
    settings = Settings(app_env="production", embedding_provider="stub", admin_api_key="a" * 16)
    with pytest.raises(RuntimeError, match="stub provider 禁止在生产环境启用"):
        settings.resolve_provider("stub", "embedding")
