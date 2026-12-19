"""HU-20/HU-21 回归：真实 Token 流、断连结损、LLM 路由兜底与有界多轮摘要。"""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest

from huida.agent.nodes import AgentDependencies
from huida.agent.router import RouteDecision, parse_route_response
from huida.agent.service import AgentService
from huida.agent.synthesis import MAX_HISTORY_SUMMARY_CHARS, build_synthesis_messages
from huida.config import Settings
from huida.providers.llm import LLMProvider


class _StubBiz:
    def __init__(self) -> None:
        self.order_calls: list[str] = []

    async def get_order_detail(self, *, order_no: str, allowed_departments, request_id: str = ""):
        self.order_calls.append(order_no)
        return {
            "found": True,
            "order": {
                "orderNo": order_no,
                "productName": "企业安全网关",
                "totalAmount": 389.0,
                "status": "paid",
                "departmentCode": "ops_dept",
            },
        }

    async def check_inventory(self, **_: Any) -> dict[str, Any]:
        return {"items": []}

    async def create_refund_draft(self, **_: Any) -> dict[str, Any]:
        return {"ok": False}


@pytest.mark.asyncio
async def test_synthesize_stream_emits_real_token_deltas() -> None:
    async def _stream(_state):
        for token in ["根", "据", "制", "度", "回答"]:
            yield token

    svc = AgentService(deps=AgentDependencies(synthesize_stream_fn=_stream))
    events = [
        event
        async for event in svc.stream_query(
            query="公司制度如何规定？",
            allowed_departments=["public"],
            thread_id="th-token-1",
        )
    ]

    deltas = [payload["content"] for name, payload in events if name == "delta"]
    assert deltas == ["根", "据", "制", "度", "回答"]
    done = dict(events)["done"]
    assert done["token_stream"] is True


@pytest.mark.asyncio
async def test_token_stream_stops_immediately_when_client_disconnects() -> None:
    produced = 0

    async def _stream(_state):
        nonlocal produced
        for idx in range(50):
            produced += 1
            yield f"tok-{idx}"

    svc = AgentService(deps=AgentDependencies(synthesize_stream_fn=_stream))
    checks = 0

    async def _disconnect_after_first_token() -> bool:
        nonlocal checks
        checks += 1
        return checks >= 4

    events = [
        event
        async for event in svc.stream_query(
            query="公司制度如何规定？",
            allowed_departments=["public"],
            thread_id="th-token-abort",
            is_disconnected=_disconnect_after_first_token,
        )
    ]

    deltas = [payload["content"] for name, payload in events if name == "delta"]
    assert len(deltas) <= 1
    assert all(name != "done" for name, _ in events)


@pytest.mark.asyncio
async def test_ambiguous_query_uses_llm_route_and_resolves_coreference() -> None:
    biz = _StubBiz()
    route_calls: list[tuple[str, str]] = []

    async def _route(query: str, history: str):
        route_calls.append((query, history))
        return RouteDecision(
            intent="ops_mcp",
            order_no="ORD-20261205-003",
            resolved_query="查询订单 ORD-20261205-003 的最新状态",
        )

    svc = AgentService(deps=AgentDependencies(biz_client=biz, route_fn=_route))  # type: ignore[arg-type]
    events = [
        event
        async for event in svc.stream_query(
            query="那个订单怎么样了？",
            allowed_departments=["public", "ops_dept"],
            thread_id="th-route-coref",
        )
    ]

    assert route_calls and route_calls[0][0] == "那个订单怎么样了？"
    intents = [payload["intent"] for name, payload in events if name == "intent"]
    assert intents == ["ops_mcp"]
    assert biz.order_calls == ["ORD-20261205-003"]


@pytest.mark.asyncio
async def test_multi_turn_summary_is_bounded_and_reaches_llm_router() -> None:
    long_answer = "第一轮问题：售后退款制度条款。" + ("详细说明" * 500)
    histories: list[str] = []

    async def _stream(_state):
        yield long_answer

    async def _route(_query: str, history: str):
        histories.append(history)
        return RouteDecision(intent="rag_kb", resolved_query="售后退款制度有什么规定？")

    svc = AgentService(
        deps=AgentDependencies(synthesize_stream_fn=_stream, route_fn=_route),
    )
    first_events = [
        event
        async for event in svc.stream_query(
            query="售后退款制度有什么规定？",
            allowed_departments=["public"],
            thread_id="th-history",
        )
    ]
    assert "第一轮问题" in "".join(p["content"] for n, p in first_events if n == "delta")

    second_events = [
        event
        async for event in svc.stream_query(
            query="那它呢？",
            allowed_departments=["public"],
            thread_id="th-history",
        )
    ]
    assert second_events
    assert histories, "ambiguous follow-up should invoke LLM route fallback"
    assert "售后退款制度" in histories[0]
    assert len(histories[0]) <= MAX_HISTORY_SUMMARY_CHARS


def test_route_response_parser_accepts_json_and_sanitizes_invalid_output() -> None:
    parsed = parse_route_response(
        '```json\n{"intent":"ops_mcp","order_no":"ord-20261205-003",'
        '"resolved_query":"查询订单 ORD-20261205-003","wants_refund":true}\n```',
        query="那个订单怎么样了？",
    )
    assert parsed is not None
    assert parsed.intent == "ops_mcp"
    assert parsed.order_no == "ORD-20261205-003"
    assert parsed.wants_refund is True
    assert parsed.resolved_query == "查询订单 ORD-20261205-003"

    assert parse_route_response("not-json", query="x") is None
    assert parse_route_response('{"intent":"drop_table"}', query="x") is None


def test_synthesis_prompt_contains_history_context_and_sources() -> None:
    messages = build_synthesis_messages(
        {
            "query": "那退款呢？",
            "history_summary": "用户：订单 ORD-20261205-003 状态？\n助手：已支付。",
            "rag_context": "[1] 来源：售后制度.pdf\n7 天内可退。",
            "rag_citations": [{"ref_index": 1, "filename": "售后制度.pdf", "page_no": 3}],
        }
    )
    joined = "\n".join(message["content"] for message in messages)
    assert "最近对话摘要" in joined
    assert "ORD-20261205-003" in joined
    assert "[1]" in joined
    assert "那退款呢？" in joined


@pytest.mark.asyncio
async def test_llm_provider_async_stream_chat_yields_tokens(monkeypatch: pytest.MonkeyPatch) -> None:
    class _FakeStream:
        def __init__(self) -> None:
            self._chunks = [
                SimpleNamespace(choices=[SimpleNamespace(delta=SimpleNamespace(content="企"))]),
                SimpleNamespace(choices=[SimpleNamespace(delta=SimpleNamespace(content="业"))]),
                SimpleNamespace(choices=[]),
            ]

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args) -> None:
            return None

        def __aiter__(self):
            async def _iter():
                for chunk in self._chunks:
                    yield chunk

            return _iter()

    class _FakeCompletions:
        async def create(self, **_kwargs):
            return _FakeStream()

    provider = LLMProvider(Settings(), provider="local_openai")
    provider._async_client = SimpleNamespace(  # type: ignore[assignment]
        chat=SimpleNamespace(completions=_FakeCompletions())
    )
    tokens = [
        token
        async for token in provider.async_stream_chat(messages=[{"role": "user", "content": "hi"}])
    ]
    assert tokens == ["企", "业"]
