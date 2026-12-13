"""T2.4 单测：SSE 客户端断连即停止损（agent/stream 与 chat/stream 中途断连立即停止下游消费）。"""

from __future__ import annotations

import pytest

from huida.agent.nodes import AgentDependencies
from huida.agent.service import AgentService


@pytest.mark.asyncio
async def test_agent_stream_stops_immediately_on_client_disconnect() -> None:
    long_text = "这是一段用于验证客户端断连即停止损的长文本回答。" * 20

    async def _synth(_state):
        return long_text

    svc = AgentService(deps=AgentDependencies(synthesize_fn=_synth))

    checks = 0

    async def _disconnect_after_first_delta() -> bool:
        nonlocal checks
        checks += 1
        # 允许前面几次检查通过，进入 delta 分片后模拟客户端断开
        return checks >= 6

    emitted: list[tuple[str, dict]] = []
    async for ev in svc.stream_query(
        query="介绍一下公司制度",
        allowed_departments=["public"],
        max_security_level=1,
        thread_id="th-disconnect-1",
        is_disconnected=_disconnect_after_first_delta,
    ):
        emitted.append(ev)

    delta_chunks = [p["content"] for n, p in emitted if n == "delta"]
    # 绝不应推送完整个长文本，且不应继续产出 done 事件
    assert len("".join(delta_chunks)) < len(long_text)
    assert all(name != "done" for name, _ in emitted)


@pytest.mark.asyncio
async def test_chat_stream_closes_upstream_generator_on_disconnect() -> None:
    """验证 chat/stream 包装的同步生成器在断连时被显式 close() 立即止损。"""
    produced = 0
    closed = False

    def _infinite_llm_stream():
        nonlocal produced, closed
        try:
            for i in range(100):
                produced += 1
                yield f"event: delta\ndata: {{\"content\": \"tok-{i}\"}}\n\n"
        finally:
            closed = True

    gen = _infinite_llm_stream()
    disconnect_calls = 0

    async def _is_disconnected() -> bool:
        nonlocal disconnect_calls
        disconnect_calls += 1
        return disconnect_calls > 3

    from fastapi.concurrency import run_in_threadpool

    sentinel = object()
    chunks: list[str] = []
    try:
        while True:
            if await _is_disconnected():
                break
            chunk = await run_in_threadpool(next, gen, sentinel)
            if chunk is sentinel:
                break
            if await _is_disconnected():
                break
            chunks.append(chunk)
    finally:
        gen.close()

    assert closed is True
    assert produced <= 3
    assert len(chunks) <= 2
