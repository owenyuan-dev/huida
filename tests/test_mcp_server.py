"""T2.1 单测：MCP Server 异步 httpx 桥接 Java 内部签名 API（零直连数据库、透传追踪与部门头）。"""

from __future__ import annotations

import json
from pathlib import Path

import httpx
import pytest
from starlette.responses import JSONResponse

from huida.agent.biz_client import JavaBizClient
from mcp_server import server as mcp_mod


@pytest.mark.asyncio
async def test_mcp_tools_forward_headers_to_java_internal_api() -> None:
    captured: list[tuple[str, str, dict[str, str], dict | None]] = []

    def _handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8")) if request.content else None
        captured.append((request.method, str(request.url), dict(request.headers), body))

        if request.url.path == "/internal/v1/orders/ORD-20261205-003":
            return httpx.Response(
                200,
                json={
                    "found": True,
                    "order": {
                        "id": "3",
                        "orderNo": "ORD-20261205-003",
                        "departmentCode": "ops_dept",
                        "totalAmount": 389.0,
                        "status": "paid",
                    },
                },
            )
        if request.url.path == "/internal/v1/products/inventory":
            return httpx.Response(
                200,
                json={"items": [{"skuCode": "HD-OPS-003", "stock": 95}], "count": 1},
            )
        if request.url.path == "/internal/v1/refunds/draft":
            return httpx.Response(
                200,
                json={
                    "ok": True,
                    "orderNo": "ORD-20261205-003",
                    "amount": 389.0,
                    "threshold": 200.0,
                    "orderStatus": "refund_pending",
                    "requiresHumanApproval": True,
                    "approvalId": "42",
                },
            )
        return httpx.Response(404, json={"code": "ORDER_NOT_FOUND", "message": "not found"})

    async_client = httpx.AsyncClient(transport=httpx.MockTransport(_handler))
    bridge = JavaBizClient(
        base_url="http://java-biz:8090",
        internal_token="secret-internal-tok",
        client=async_client,
    )
    mcp_mod.set_biz_client(bridge)
    try:
        tok1 = mcp_mod.set_caller_context(
            mcp_mod.McpCallerContext(
                allowed_departments=("public", "ops_dept"),
                requester="ops_user",
                request_id="req-mcp-1",
                thread_id="th-1",
            )
        )
        try:
            order_res = await mcp_mod.get_order_detail(order_no="ORD-20261205-003")
        finally:
            mcp_mod.reset_caller_context(tok1)
        assert order_res["found"] is True
        assert order_res["order"]["totalAmount"] == 389.0

        tok2 = mcp_mod.set_caller_context(
            mcp_mod.McpCallerContext(
                allowed_departments=("ops_dept",),
                requester="ops_user",
                request_id="req-mcp-2",
                thread_id="th-1",
            )
        )
        try:
            inv_res = await mcp_mod.check_inventory(keyword="网关")
        finally:
            mcp_mod.reset_caller_context(tok2)
        assert inv_res["count"] == 1

        tok3 = mcp_mod.set_caller_context(
            mcp_mod.McpCallerContext(
                allowed_departments=("ops_dept",),
                requester="ops_user",
                request_id="req-mcp-3",
                thread_id="th-1",
            )
        )
        try:
            refund_res = await mcp_mod.create_refund_draft(
                order_no="ORD-20261205-003",
                reason="客户买错",
                policy_citation="[1] 售后制度",
            )
        finally:
            mcp_mod.reset_caller_context(tok3)
        assert refund_res["ok"] is True
        assert refund_res["requiresHumanApproval"] is True
        assert refund_res["approvalId"] == "42"
    finally:
        mcp_mod.set_biz_client(None)
        await async_client.aclose()

    assert len(captured) == 3
    for _, _, hdrs, _ in captured:
        assert hdrs["x-internal-token"] == "secret-internal-tok"
    assert captured[0][2]["x-allowed-departments"] == "public,ops_dept"
    assert captured[0][2]["x-request-id"] == "req-mcp-1"
    assert captured[2][3] is not None
    assert captured[2][3]["orderNo"] == "ORD-20261205-003"
    assert captured[2][3]["requester"] == "ops_user"


def test_mcp_tool_signatures_do_not_expose_privilege_params() -> None:
    """C2 回归测试：MCP Tool 签名绝不允许暴露 allowed_departments / requester 供 LLM 伪造。"""
    import inspect

    for fn in (mcp_mod.get_order_detail, mcp_mod.check_inventory, mcp_mod.create_refund_draft):
        params = set(inspect.signature(fn).parameters.keys())
        assert "allowed_departments" not in params
        assert "requester" not in params
        assert "thread_id" not in params


@pytest.mark.asyncio
async def test_mcp_client_handles_timeout_gracefully() -> None:
    def _timeout_handler(_request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("timed out")

    async_client = httpx.AsyncClient(transport=httpx.MockTransport(_timeout_handler))
    bridge = JavaBizClient(base_url="http://java-biz:8090", internal_token="tok", client=async_client)
    try:
        res = await bridge.get_order_detail(order_no="ORD-1", allowed_departments=["ops_dept"])
        assert res["found"] is False
        assert res["error"] == "UPSTREAM_TIMEOUT"
    finally:
        await async_client.aclose()


def test_mcp_server_has_no_direct_psycopg_usage() -> None:
    src = Path("mcp_server/server.py").read_text(encoding="utf-8")
    assert "psycopg" not in src


@pytest.mark.asyncio
async def test_mcp_internal_token_middleware_enforces_401_and_isolates_caller_context() -> None:
    captured: list[mcp_mod.McpCallerContext] = []

    async def capture_app(scope, receive, send) -> None:  # type: ignore[no-untyped-def]
        captured.append(mcp_mod.get_caller_context())
        await JSONResponse({"ok": True})(scope, receive, send)

    middleware = mcp_mod.InternalTokenMiddleware(capture_app, token="secret-internal-token")
    transport = httpx.ASGITransport(app=middleware)
    async with httpx.AsyncClient(transport=transport, base_url="http://mcp") as client:
        missing = await client.post("/mcp")
        assert missing.status_code == 401

        invalid = await client.post("/mcp", headers={"X-Internal-Token": "wrong-token"})
        assert invalid.status_code == 401

        ok = await client.post(
            "/mcp",
            headers={
                "X-Internal-Token": "secret-internal-token",
                "X-Allowed-Departments": "public, ops_dept",
                "X-User-Id": "ops_user",
                "X-Request-ID": "req-mcp-ctx",
                "X-Thread-Id": "th-mcp-ctx",
            },
        )
        assert ok.status_code == 200

        # 第二个请求不携带部门头，必须回落到最小权限 public，证明 ContextVar 已 reset 隔离
        second = await client.post("/mcp", headers={"X-Internal-Token": "secret-internal-token"})
        assert second.status_code == 200

    assert captured[0].allowed_departments == ("public", "ops_dept")
    assert captured[0].requester == "ops_user"
    assert captured[0].request_id == "req-mcp-ctx"
    assert captured[0].thread_id == "th-mcp-ctx"
    assert captured[1].allowed_departments == ("public",)
    assert captured[1].requester == "agent"


@pytest.mark.asyncio
async def test_mcp_middleware_fails_closed_without_configured_token_and_exempts_health() -> None:
    calls: list[str] = []

    async def capture_app(scope, receive, send) -> None:  # type: ignore[no-untyped-def]
        calls.append(scope.get("path", ""))
        await JSONResponse({"ok": True})(scope, receive, send)

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=mcp_mod.InternalTokenMiddleware(capture_app, token="")),
        base_url="http://mcp",
    ) as client:
        blocked = await client.post("/mcp")
        assert blocked.status_code == 503

        health = await client.get("/health")
        assert health.status_code == 200

    assert calls == ["/health"]


@pytest.mark.asyncio
async def test_built_http_app_health_is_public_and_mcp_path_requires_token(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(mcp_mod, "MCP_INTERNAL_TOKEN", "secret-internal-token")
    app = mcp_mod.build_http_app()

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://mcp") as client:
        health = await client.get("/health")
        assert health.status_code == 200

        denied = await client.post("/mcp")
        assert denied.status_code == 401
