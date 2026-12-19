"""HU-43：Python /metrics 暴露 HTTP 与业务指标。"""

from __future__ import annotations

from fastapi.testclient import TestClient

from huida.api.main import create_app


def test_python_metrics_endpoint_exposes_http_and_business_metrics() -> None:
    client = TestClient(create_app())
    resp = client.get("/metrics")
    assert resp.status_code == 200
    text = resp.text
    assert "http_requests_total" in text or "http_request" in text
    assert "huida_llm_tokens_total" in text
    assert "huida_agent_refusals_total" in text
    assert "huida_rate_limit_rejections_total" in text


def test_api_version_header_is_stable_for_v1() -> None:
    client = TestClient(create_app())
    resp = client.get("/api/v1/not-exists")
    assert resp.status_code == 404
    assert resp.headers.get("x-api-version") == "v1"
