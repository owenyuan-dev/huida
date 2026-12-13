"""T3.1 单测：可观测与本地离线审计降级（无 Key 静默 No-Op、自托管 Langfuse 接入、异常降级与脱敏）。"""

from __future__ import annotations

import sys
import types

from huida.config import Settings
from huida.observability.tracing import AuditTracer


def test_tracer_noops_silently_when_langfuse_unconfigured() -> None:
    tracer = AuditTracer(Settings(langfuse_public_key="", langfuse_secret_key=""))
    assert tracer.is_langfuse_configured() is False
    assert tracer.langgraph_callbacks(trace_name="test") == []
    status = tracer.status()
    assert status.backend == "local_audit"
    assert status.langfuse_enabled is False


def test_tracer_initializes_self_hosted_langfuse_callback_lazily(monkeypatch) -> None:
    created: list[dict] = []

    class _FakeCallbackHandler:
        def __init__(self, **kwargs):
            created.append(kwargs)

    fake_pkg = types.ModuleType("langfuse")
    fake_lc = types.ModuleType("langfuse.langchain")
    fake_lc.CallbackHandler = _FakeCallbackHandler  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "langfuse", fake_pkg)
    monkeypatch.setitem(sys.modules, "langfuse.langchain", fake_lc)

    tracer = AuditTracer(
        Settings(
            langfuse_public_key="pk-lf-selfhosted",
            langfuse_secret_key="sk-lf-selfhosted",
            langfuse_host="http://langfuse.internal:3000",
        )
    )
    cbs = tracer.langgraph_callbacks(
        trace_name="huida.agent.stream",
        user_id="ops_user",
        session_id="th-1",
        request_id="req-trace-1",
    )
    assert len(cbs) == 1
    assert created[0]["host"] == "http://langfuse.internal:3000"
    assert created[0]["user_id"] == "ops_user"


def test_tracer_degrades_gracefully_when_langfuse_init_raises(monkeypatch) -> None:
    class _BrokenCallbackHandler:
        def __init__(self, **_kwargs):
            raise ConnectionError("offline air-gapped network")

    fake_pkg = types.ModuleType("langfuse")
    fake_lc = types.ModuleType("langfuse.langchain")
    fake_lc.CallbackHandler = _BrokenCallbackHandler  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "langfuse", fake_pkg)
    monkeypatch.setitem(sys.modules, "langfuse.langchain", fake_lc)

    tracer = AuditTracer(
        Settings(
            langfuse_public_key="pk-lf-test",
            langfuse_secret_key="sk-lf-test",
            langfuse_host="http://unreachable.local:3000",
        )
    )
    assert tracer.langgraph_callbacks(trace_name="huida.agent.stream") == []


def test_tracer_default_host_is_private_not_cloud() -> None:
    s = Settings()
    assert "cloud.langfuse.com" not in s.langfuse_host


def test_audit_event_redacts_secrets_recursively_and_stores_metadata() -> None:
    tracer = AuditTracer(Settings())
    entry = tracer.record_event(
        "agent_stream_completed",
        user_id="ops_user",
        thread_id="th-audit-1",
        request_id="req-audit-1",
        metadata={
            "note": "Authorization: Bearer eyJhbGciOiJIUzI1NiJ9.payload.sig key_sk-secret1234567890",
            "nested": {
                "header": "x-internal-token: my-super-secret",
                "items": ["Basic dXNlcjpwYXNzMTIzNDU="],
            },
            "latency_ms": 142,
        },
    )
    assert entry["request_id"] == "req-audit-1"
    assert "eyJhbGciOiJIUzI1NiJ9" not in entry["metadata"]["note"]
    assert "sk-secret1234567890" not in entry["metadata"]["note"]
    assert "my-super-secret" not in entry["metadata"]["nested"]["header"]
    assert "dXNlcjpwYXNzMTIzNDU=" not in entry["metadata"]["nested"]["items"][0]
    assert len(tracer.recent_events) == 1
