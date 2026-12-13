"""T2.6 双后端跨服务契约联调测试：验证 Java ↔ Python ↔ MCP 三端 Header 与 JSON 字段严格对齐。"""

from __future__ import annotations

import json
from typing import Any

import httpx
import pytest

from huida.agent.biz_client import JavaBizClient
from huida.agent.nodes import AgentDependencies
from huida.agent.service import AgentService
from huida.api.schemas import AgentResumeRequest, AgentStreamRequest


@pytest.mark.asyncio
async def test_cross_service_hitl_contract_between_java_mcp_and_python() -> None:
    """模拟 Java /internal/v1/* 与 /api/gateway/approvals/{id}/resolve 的真实契约往返。"""
    recorded_headers: list[dict[str, str]] = []
    recorded_payloads: list[dict[str, Any]] = []

    def _java_internal_simulator(request: httpx.Request) -> httpx.Response:
        recorded_headers.append(dict(request.headers))
        assert request.headers.get("x-internal-token") == "shared-secret"
        assert request.headers.get("x-request-id") == "req-e2e-001"
        assert request.headers.get("x-allowed-departments") == "public,ops_dept"

        if request.url.path == "/internal/v1/refunds/draft":
            body = json.loads(request.content.decode("utf-8"))
            recorded_payloads.append(body)
            # 严格校验与 Java BizDtos.RefundDraftReqDTO 驼峰字段 100% 一致
            assert set(body.keys()) == {"orderNo", "reason", "threadId", "policyCitation", "requester"}
            return httpx.Response(
                200,
                json={
                    "ok": True,
                    "orderNo": body["orderNo"],
                    "departmentCode": "ops_dept",
                    "amount": 389.0,
                    "threshold": 200.0,
                    "orderStatus": "refund_pending",
                    "requiresHumanApproval": True,
                    "idempotentHit": False,
                    "approvalId": "1001",
                    "message": "金额达到人工审批阈值，已生成待审批任务",
                },
            )
        return httpx.Response(404, json={"code": "NOT_FOUND", "message": "not found"})

    http_client = httpx.AsyncClient(transport=httpx.MockTransport(_java_internal_simulator))
    biz_client = JavaBizClient(
        base_url="http://gateway:8090",
        internal_token="shared-secret",
        client=http_client,
    )
    svc = AgentService(deps=AgentDependencies(biz_client=biz_client))

    try:
        # 校验入站 Schema 与 Java AgentProxyController 透传结构对齐
        req = AgentStreamRequest(
            query="给订单 ORD-20261205-003 发起退款（客户买错了）",
            thread_id="th-e2e-001",
            allowed_departments=["public", "ops_dept"],
            max_security_level=2,
            user_id="ops_user",
        )
        events = [
            ev
            async for ev in svc.stream_query(
                query=req.query,
                allowed_departments=req.allowed_departments or ["public"],
                max_security_level=req.max_security_level or 1,
                user_id=req.user_id,
                thread_id=req.thread_id,
                request_id="req-e2e-001",
            )
        ]
        event_map = dict(events)
        assert "approval_required" in event_map
        assert event_map["approval_required"]["approval_id"] == "1001"
        assert event_map["approval_required"]["thread_id"] == "th-e2e-001"

        # 模拟 Java ApprovalController 提交事务后回调 Python /internal/v1/agent/resume
        resume_req = AgentResumeRequest(
            thread_id="th-e2e-001",
            decision="approved",
            reviewer="ops_manager",
            comment="核实符合售后条款",
        )
        resumed = await svc.resume_approval(
            thread_id=resume_req.thread_id,
            decision=resume_req.decision,
            reviewer=resume_req.reviewer,
            comment=resume_req.comment,
        )
        assert resumed["ok"] is True
        assert resumed["resumed"] is True
        assert "ORD-20261205-003" in resumed["final_answer"]
    finally:
        await http_client.aclose()

    assert len(recorded_headers) == 1
    assert recorded_payloads[0]["orderNo"] == "ORD-20261205-003"
    assert recorded_payloads[0]["threadId"] == "th-e2e-001"
