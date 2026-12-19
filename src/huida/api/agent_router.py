"""FastAPI Agent SSE 流式与内部 HITL 恢复路由（Fail-Closed 鉴权 + 断连即停止损）。"""

from __future__ import annotations

import json
import logging
from collections.abc import AsyncIterator, Callable
from typing import Annotated, Any

from fastapi import APIRouter, Header, HTTPException, Request
from fastapi.responses import StreamingResponse

from huida.agent.service import AgentService
from huida.api.middleware import (
    is_admin_request,
    is_trusted_internal_request,
    resolve_effective_kb_ids,
    resolve_max_security_level,
)
from huida.api.public_guard import enforce_public_quota
from huida.api.schemas import AgentResumeRequest, AgentStreamRequest
from huida.config import Settings, get_settings
from huida.observability.logging import get_request_id

logger = logging.getLogger(__name__)


def _sse_frame(event: str, payload: dict[str, Any]) -> str:
    return f"event: {event}\ndata: {json.dumps(payload, ensure_ascii=False, default=str)}\n\n"


def _require_trusted_caller(
    *,
    internal_token: str | None,
    x_admin_key: str | None,
    authorization: str | None,
    settings: Settings,
) -> tuple[bool, bool]:
    """Fail-Closed 鉴权：配置了 INTERNAL_API_TOKEN 或 ADMIN_API_KEY 时，未认证请求一律 401 拦截。"""
    trusted_internal = is_trusted_internal_request(internal_token, settings)
    trusted_admin = is_admin_request(
        x_admin_key=x_admin_key,
        authorization=authorization,
        settings=settings,
    )
    has_any_auth_configured = bool(
        (settings.internal_api_token or "").strip() or (settings.admin_api_key or "").strip()
    )
    if has_any_auth_configured and not (trusted_internal or trusted_admin):
        raise HTTPException(status_code=401, detail="缺少或无效的服务鉴权令牌")
    return trusted_internal, trusted_admin


def _require_internal_caller(
    *,
    x_internal_token: str | None,
    x_admin_key: str | None,
    authorization: str | None,
    settings: Settings,
) -> None:
    """内部接口 Fail-Closed 鉴权：内部签名优先，其次管理员 Key；均未配置时直接 503。"""
    expected_internal = (settings.internal_api_token or "").strip()
    if expected_internal:
        if not is_trusted_internal_request(x_internal_token, settings):
            raise HTTPException(status_code=401, detail="缺少或无效的内部服务签名令牌")
        return
    if (settings.admin_api_key or "").strip():
        if not is_admin_request(
            x_admin_key=x_admin_key,
            authorization=authorization,
            settings=settings,
        ):
            raise HTTPException(status_code=401, detail="缺少或无效的管理员 API Key")
        return
    raise HTTPException(status_code=503, detail="未配置内部服务签名令牌，已拒绝内部请求")


def resolve_allowed_departments(
    *,
    body_departments: list[str] | None,
    header_departments: str | None,
    internal_token: str | None,
    settings: Settings,
    x_admin_key: str | None = None,
    authorization: str | None = None,
) -> list[str]:
    """Fail-Closed 解析有效部门权限集合：配置内部签名时仅采信 Java 网关透传头或管理员。"""
    expected = (settings.internal_api_token or "").strip()

    def _parse_csv(raw: str | None) -> list[str]:
        if not raw:
            return []
        return [item.strip() for item in raw.split(",") if item.strip()]

    if expected:
        if is_trusted_internal_request(internal_token, settings):
            parsed = _parse_csv(header_departments)
            if parsed:
                return parsed
            return [d.strip() for d in (body_departments or []) if d.strip()] or ["public"]
        if is_admin_request(x_admin_key=x_admin_key, authorization=authorization, settings=settings):
            return [d.strip() for d in (body_departments or []) if d.strip()] or ["*"]
        return ["public"]

    parsed_hdr = _parse_csv(header_departments)
    if parsed_hdr:
        return parsed_hdr
    if body_departments:
        cleaned = [d.strip() for d in body_departments if d.strip()]
        if cleaned:
            return cleaned
    return ["public"]


def build_agent_router(service_getter: Callable[[], AgentService]) -> APIRouter:
    router = APIRouter(tags=["agent"])

    @router.post("/api/v1/agent/stream")
    async def agent_stream(
        request: Request,
        body: AgentStreamRequest,
        x_internal_token: Annotated[str | None, Header()] = None,
        x_allowed_departments: Annotated[str | None, Header()] = None,
        x_max_security_level: Annotated[str | None, Header()] = None,
        x_user_id: Annotated[str | None, Header()] = None,
        x_admin_key: Annotated[str | None, Header()] = None,
        authorization: Annotated[str | None, Header()] = None,
    ) -> StreamingResponse:
        settings = get_settings()
        trusted_internal, trusted_admin = _require_trusted_caller(
            internal_token=x_internal_token,
            x_admin_key=x_admin_key,
            authorization=authorization,
            settings=settings,
        )
        if not (trusted_internal or trusted_admin):
            await enforce_public_quota(request, kind="chat")
        allowed_depts = resolve_allowed_departments(
            body_departments=body.allowed_departments,
            header_departments=x_allowed_departments,
            internal_token=x_internal_token,
            settings=settings,
            x_admin_key=x_admin_key,
            authorization=authorization,
        )
        max_sec = resolve_max_security_level(
            body_level=body.max_security_level,
            header_level=x_max_security_level,
            internal_token=x_internal_token,
            settings=settings,
            x_admin_key=x_admin_key,
            authorization=authorization,
        )
        effective_sec = max_sec if max_sec is not None else 1
        effective_kb_ids = resolve_effective_kb_ids(
            body.kb_ids,
            x_admin_key=x_admin_key,
            authorization=authorization,
            x_internal_token=x_internal_token,
            language=body.language,
            settings=settings,
        )
        if trusted_internal and (x_user_id or "").strip():
            effective_user = (x_user_id or "").strip()
        elif trusted_admin:
            effective_user = body.user_id
        else:
            effective_user = "anonymous"

        request_id = get_request_id()
        svc = service_getter()

        async def _event_stream() -> AsyncIterator[str]:
            try:
                async for event_name, payload in svc.stream_query(
                    query=body.query,
                    allowed_departments=allowed_depts,
                    max_security_level=effective_sec,
                    kb_ids=effective_kb_ids,
                    user_id=effective_user,
                    thread_id=body.thread_id,
                    request_id=request_id,
                    is_disconnected=request.is_disconnected,
                ):
                    if await request.is_disconnected():
                        logger.info("SSE agent_stream closed on client disconnect request_id=%s", request_id)
                        break
                    yield _sse_frame(event_name, payload)
            except Exception as exc:
                logger.exception("Agent SSE stream failed request_id=%s: %s", request_id, exc.__class__.__name__)
                if not await request.is_disconnected():
                    yield _sse_frame(
                        "error",
                        {
                            "code": "AGENT_STREAM_ERROR",
                            "message": "智能副驾驶处理异常，请稍后重试",
                            "request_id": request_id,
                        },
                    )

        return StreamingResponse(
            _event_stream(),
            media_type="text/event-stream; charset=utf-8",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "X-Accel-Buffering": "no",
            },
        )

    @router.post("/internal/v1/agent/resume")
    async def internal_resume_agent(
        body: AgentResumeRequest,
        x_internal_token: Annotated[str | None, Header()] = None,
        x_admin_key: Annotated[str | None, Header()] = None,
        authorization: Annotated[str | None, Header()] = None,
    ) -> dict[str, Any]:
        """内部签名接口：由 Java 在审批短事务提交后回调，以 Command(resume) 恢复 LangGraph 线程。"""
        settings = get_settings()
        _require_internal_caller(
            x_internal_token=x_internal_token,
            x_admin_key=x_admin_key,
            authorization=authorization,
            settings=settings,
        )

        svc = service_getter()
        return await svc.resume_approval(
            thread_id=body.thread_id,
            decision=body.decision,
            reviewer=body.reviewer,
            comment=body.comment,
            approval_id=body.approval_id,
        )

    @router.get("/internal/v1/agent/threads/{thread_id}")
    async def internal_agent_thread_status(
        thread_id: str,
        x_internal_token: Annotated[str | None, Header()] = None,
        x_user_id: Annotated[str | None, Header()] = None,
        x_admin_key: Annotated[str | None, Header()] = None,
        authorization: Annotated[str | None, Header()] = None,
    ) -> dict[str, Any]:
        """内部签名接口：供 Java 代发起人查询线程审批终态与最终恢复答复。"""
        settings = get_settings()
        _require_internal_caller(
            x_internal_token=x_internal_token,
            x_admin_key=x_admin_key,
            authorization=authorization,
            settings=settings,
        )
        requester = (x_user_id or "").strip()
        if not requester:
            raise HTTPException(status_code=401, detail="缺少 X-User-Id，无法校验线程归属")
        result = await service_getter().get_thread_status(thread_id=thread_id, user_id=requester)
        if result.get("status") == "forbidden":
            raise HTTPException(status_code=403, detail="无权访问其他用户的会话线程")
        if result.get("status") == "not_found":
            raise HTTPException(status_code=404, detail="会话线程不存在")
        return result

    return router
