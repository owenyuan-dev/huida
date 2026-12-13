"""T2.4 单测：FastAPI Agent SSE 路由、内部 /internal/v1/agent/resume 签名鉴权与权限 Fail-Closed。"""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from huida.agent.nodes import AgentDependencies
from huida.agent.service import AgentService
from huida.api import agent_router as agent_router_mod
from huida.api.main import create_app, state
from huida.config import Settings


class _StubBiz:
    async def create_refund_draft(self, **kwargs: Any) -> dict[str, Any]:
        return {
            "ok": True,
            "orderNo": kwargs["order_no"],
            "departmentCode": "ops_dept",
            "amount": 389.0,
            "threshold": 200.0,
            "orderStatus": "refund_pending",
            "requiresHumanApproval": True,
            "approvalId": "99",
            "message": "需人工审批",
        }


def test_agent_stream_and_internal_resume_enforce_signature(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        agent_router_mod,
        "get_settings",
        lambda: Settings(internal_api_token="sec-internal-tok"),
    )
    state.agent = AgentService(deps=AgentDependencies(biz_client=_StubBiz()))  # type: ignore[arg-type]
    app = create_app()
    client = TestClient(app, raise_server_exceptions=False)

    # 0) C3 回归：配置了 INTERNAL_API_TOKEN 时，未带鉴权头直调 /api/v1/agent/stream 必须 401 拒绝
    r_stream_unauth = client.post(
        "/api/v1/agent/stream",
        json={"query": "查一下公司制度", "thread_id": "th-unauth"},
    )
    assert r_stream_unauth.status_code == 401

    # 1) 流式触发大额退款审批挂起
    resp = client.post(
        "/api/v1/agent/stream",
        headers={
            "X-Internal-Token": "sec-internal-tok",
            "X-Allowed-Departments": "ops_dept",
            "X-Max-Security-Level": "2",
            "X-User-Id": "ops_user",
            "X-Request-ID": "req-agent-1",
        },
        json={"query": "帮我把订单 ORD-20261205-003 发起退款（买错了）", "thread_id": "th-api-1"},
    )
    assert resp.status_code == 200
    assert resp.headers["X-Request-ID"] == "req-agent-1"
    assert resp.headers["X-Accel-Buffering"] == "no"
    assert "event: approval_required" in resp.text
    assert '"approval_id": "99"' in resp.text

    # 2) 缺内部签名调 /internal/v1/agent/resume 必须 401 拒绝
    r_unauth = client.post(
        "/internal/v1/agent/resume",
        json={"thread_id": "th-api-1", "decision": "approved", "reviewer": "ops_manager"},
    )
    assert r_unauth.status_code == 401

    # 2.5) H5 回归：approval_id 不匹配时拒绝误恢复
    r_mismatch = client.post(
        "/internal/v1/agent/resume",
        headers={"X-Internal-Token": "sec-internal-tok"},
        json={
            "thread_id": "th-api-1",
            "approval_id": "9999",
            "decision": "approved",
            "reviewer": "ops_manager",
        },
    )
    assert r_mismatch.status_code == 200
    assert r_mismatch.json()["ok"] is False

    # 3) 带合法内部签名与匹配 approval_id 恢复成功
    r_ok = client.post(
        "/internal/v1/agent/resume",
        headers={"X-Internal-Token": "sec-internal-tok"},
        json={
            "thread_id": "th-api-1",
            "approval_id": "99",
            "decision": "approved",
            "reviewer": "ops_manager",
            "comment": "同意退款",
        },
    )
    assert r_ok.status_code == 200
    body = r_ok.json()
    assert body["ok"] is True
    assert body["resumed"] is True
    assert "审批已通过" in body["final_answer"]


def test_agent_resume_fails_closed_when_no_token_configured(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        agent_router_mod,
        "get_settings",
        lambda: Settings(internal_api_token="", admin_api_key=""),
    )
    state.agent = AgentService(deps=AgentDependencies())
    app = create_app()
    client = TestClient(app, raise_server_exceptions=False)

    resp = client.post(
        "/internal/v1/agent/resume",
        json={"thread_id": "th-1", "decision": "approved", "reviewer": "admin"},
    )
    assert resp.status_code == 503
