"""联系表单：AI 分诊降级、Telegram 格式化与公开 KB 固定规则。"""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

from huida.api.middleware import resolve_effective_kb_ids
from huida.api.routers import contact as contact_router_module
from huida.api.routers.knowledge import _validate_source_url
from huida.api.state import state
from huida.config import Settings
from huida.contact.notify import TelegramNotifier
from huida.contact.triage import ContactTriage, _extract_json


class _FakeLlm:
    def __init__(self, reply: str | Exception) -> None:
        self.reply = reply

    def chat(self, *args, **kwargs) -> str:
        if isinstance(self.reply, Exception):
            raise self.reply
        return self.reply


def test_extract_json_handles_markdown_fence() -> None:
    raw = '```json\n{"category":"support","urgency":"high","summary":"退款","suggested_reply":"已收到"}\n```'
    assert _extract_json(raw) == {
        "category": "support",
        "urgency": "high",
        "summary": "退款",
        "suggested_reply": "已收到",
    }


def test_triage_parses_valid_json() -> None:
    triage = ContactTriage(
        _FakeLlm('{"category":"technical","urgency":"urgent","summary":"无法登录","suggested_reply":"请提供账号"}')
    )
    result = triage.analyze(name="A", contact="a@b.com", message="登录失败", transcript=[])
    assert result.category == "technical"
    assert result.urgency == "urgent"
    assert result.summary == "无法登录"


def test_triage_falls_back_on_llm_error() -> None:
    triage = ContactTriage(_FakeLlm(RuntimeError("boom")))
    result = triage.analyze(name="A", contact="a@b.com", message="需要合作", transcript=[])
    assert result.category == "other"
    assert result.urgency == "normal"
    assert result.summary == "需要合作"


def test_triage_falls_back_on_invalid_enum() -> None:
    triage = ContactTriage(_FakeLlm('{"category":"hack","urgency":"crazy","summary":"x"}'))
    result = triage.analyze(name="A", contact="a@b.com", message="x", transcript=[])
    assert result.category == "other"
    assert result.urgency == "normal"


def test_telegram_format_escapes_html() -> None:
    text = TelegramNotifier._format(
        {
            "id": 1,
            "name": "<script>",
            "contact": "a@b.com",
            "message": "hello & bye",
            "ai_category": "support",
            "ai_urgency": "high",
            "ai_summary": "summary",
        }
    )
    assert "&lt;script&gt;" in text
    assert "hello &amp; bye" in text


def test_telegram_disabled_without_credentials() -> None:
    assert TelegramNotifier("", "", enabled=True).send_contact({"id": 1}) is False


def test_source_url_validation() -> None:
    assert _validate_source_url("") == ""
    assert _validate_source_url("https://harness.owenyuan.dev/docs.html") == (
        "https://harness.owenyuan.dev/docs.html"
    )
    with pytest.raises(HTTPException):
        _validate_source_url("javascript:alert(1)")
    with pytest.raises(HTTPException):
        _validate_source_url("https://x.dev/" + "a" * 600)


def test_public_kb_ids_are_pinned(monkeypatch: pytest.MonkeyPatch) -> None:
    settings = Settings(
        app_env="production",
        internal_api_token="internal-token-123456",
        public_widget_kb_ids="7,8",
    )
    monkeypatch.setattr("huida.api.middleware.get_settings", lambda: settings)
    assert resolve_effective_kb_ids([1], x_admin_key=None, authorization=None, x_internal_token=None) == [7, 8]
    assert resolve_effective_kb_ids(
        [1], x_admin_key=None, authorization=None, x_internal_token="internal-token-123456"
    ) == [1]


def test_public_kb_missing_fails_closed(monkeypatch: pytest.MonkeyPatch) -> None:
    settings = Settings(app_env="production", internal_api_token="internal-token-123456")
    monkeypatch.setattr("huida.api.middleware.get_settings", lambda: settings)
    with pytest.raises(HTTPException) as exc:
        resolve_effective_kb_ids([1], x_admin_key=None, authorization=None, x_internal_token=None)
    assert exc.value.status_code == 503


def test_public_kb_language_routing(monkeypatch: pytest.MonkeyPatch) -> None:
    settings = Settings(
        app_env="production",
        internal_api_token="internal-token-123456",
        public_widget_kb_ids="1,2",
        public_widget_kb_ids_zh="3",
        public_widget_kb_ids_en="4",
    )
    monkeypatch.setattr("huida.api.middleware.get_settings", lambda: settings)
    assert resolve_effective_kb_ids(
        None, x_admin_key=None, authorization=None, x_internal_token=None, language="zh"
    ) == [3]
    assert resolve_effective_kb_ids(
        None, x_admin_key=None, authorization=None, x_internal_token=None, language="en"
    ) == [4]
    assert resolve_effective_kb_ids(
        None, x_admin_key=None, authorization=None, x_internal_token=None, language="auto"
    ) == [1, 2]


def test_client_ip_prefers_forwarded_for(monkeypatch: pytest.MonkeyPatch) -> None:
    from huida.api.public_guard import client_ip

    request = SimpleNamespace(
        headers={"x-forwarded-for": "203.0.113.9, 10.0.0.1", "x-real-ip": "10.0.0.1"},
        client=SimpleNamespace(host="127.0.0.1"),
    )
    settings = Settings(trust_proxy_headers=True)
    assert client_ip(request, settings) == "203.0.113.9"


class _FakeContactRepo:
    def __init__(self) -> None:
        self.calls: list[dict] = []

    def create_contact_request(self, **kwargs):
        self.calls.append(kwargs)
        return {"id": 42}


def test_submit_contact_creates_record(monkeypatch: pytest.MonkeyPatch) -> None:
    repo = _FakeContactRepo()
    monkeypatch.setattr(state, "repo", repo, raising=False)
    monkeypatch.setattr(contact_router_module, "process_contact_request", lambda _id: None)
    monkeypatch.setattr("huida.api.helpers.get_settings", lambda: Settings(app_env="development"))

    app = FastAPI()
    app.include_router(contact_router_module.build_contact_router())
    client = TestClient(app)
    response = client.post(
        "/api/v1/contact",
        json={
            "name": "Alice",
            "contact": "alice@example.com",
            "message": "需要企业版报价",
            "transcript": [{"role": "user", "content": "价格多少"}],
            "page_url": "https://harness.owenyuan.dev/docs.html",
            "language": "zh",
            "source": "docs",
            "consent": True,
            "website": "",
        },
        headers={"x-forwarded-for": "203.0.113.8"},
    )
    assert response.status_code == 200
    assert response.json()["request_id"] == 42
    assert repo.calls[0]["name"] == "Alice"
    assert repo.calls[0]["transcript"] == [{"role": "user", "content": "价格多少"}]


def test_submit_contact_honeypot_ignored(monkeypatch: pytest.MonkeyPatch) -> None:
    repo = _FakeContactRepo()
    monkeypatch.setattr(state, "repo", repo, raising=False)
    monkeypatch.setattr(contact_router_module, "process_contact_request", lambda _id: None)
    monkeypatch.setattr("huida.api.helpers.get_settings", lambda: Settings(app_env="development"))

    app = FastAPI()
    app.include_router(contact_router_module.build_contact_router())
    client = TestClient(app)
    response = client.post(
        "/api/v1/contact",
        json={
            "name": "Bot",
            "contact": "bot@example.com",
            "message": "spam message",
            "consent": True,
            "website": "https://spam.example",
        },
    )
    assert response.status_code == 200
    assert repo.calls == []
