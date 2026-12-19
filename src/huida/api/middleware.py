"""FastAPI 纯 ASGI 全链路追踪中间件、内部服务签名校验与统一脱敏异常信封。"""

from __future__ import annotations

import hmac
import logging
import re
import time
import uuid
from typing import Any

from fastapi import HTTPException
from fastapi.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from huida.config import Settings, get_settings
from huida.observability.logging import (
    get_request_id,
    log_access,
    reset_request_id,
    set_request_id,
)

logger = logging.getLogger("huida.access")
_insecure_admin_warned = False

REQUEST_ID_HEADER = "X-Request-ID"
API_VERSION_HEADER = "X-API-Version"
# 弃用路由 -> RFC 8594 Sunset 日期；当前 v1 无弃用端点，保留统一策略入口
DEPRECATED_ROUTES: dict[str, str] = {}
INTERNAL_TOKEN_HEADER = "X-Internal-Token"
_SAFE_REQUEST_ID_RE = re.compile(r"^[a-zA-Z0-9._-]{1,128}$")


def sanitize_request_id(raw: str | None) -> str:
    candidate = (raw or "").strip()
    if candidate and _SAFE_REQUEST_ID_RE.match(candidate):
        return candidate
    return str(uuid.uuid4())


class RequestContextMiddleware:
    """纯 ASGI 追踪中间件（无 BaseHTTPMiddleware SSE 缓冲隐患）：透传/生成 X-Request-ID 并记脱敏日志。"""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        headers = {k.decode("latin-1").lower(): v.decode("latin-1") for k, v in scope.get("headers", [])}
        request_id = sanitize_request_id(headers.get("x-request-id"))
        user_id = headers.get("x-user-id", "").strip()
        method = scope.get("method", "GET")
        path = scope.get("path", "")

        token = set_request_id(request_id)
        start = time.perf_counter()
        status_code = 500

        async def _send_wrapper(message: Message) -> None:
            nonlocal status_code
            if message["type"] == "http.response.start":
                status_code = int(message.get("status", 200))
                raw_headers = list(message.get("headers", []))
                raw_headers = [
                    (k, v) for k, v in raw_headers if k.decode("latin-1").lower() != "x-request-id"
                ]
                raw_headers.append((b"x-request-id", request_id.encode("latin-1")))
                if path.startswith("/api/v1"):
                    raw_headers.append((b"x-api-version", b"v1"))
                deprecated = DEPRECATED_ROUTES.get(path)
                if deprecated:
                    raw_headers.append((b"deprecation", b"true"))
                    raw_headers.append((b"sunset", deprecated.encode("latin-1")))
                message["headers"] = raw_headers
            await send(message)

        try:
            await self.app(scope, receive, _send_wrapper)
        finally:
            duration_ms = int((time.perf_counter() - start) * 1000)
            log_access(
                logger,
                method=method,
                path=path,
                status=status_code,
                duration_ms=duration_ms,
                user_id=user_id,
            )
            reset_request_id(token)


def verify_internal_token(candidate: str | None, settings: Settings) -> None:
    """恒定时间比对内部服务签名令牌（配置了 INTERNAL_API_TOKEN 时强制生效）。"""
    expected = (settings.internal_api_token or "").strip()
    if not expected:
        return
    if not candidate or not hmac.compare_digest(candidate.strip(), expected):
        raise HTTPException(status_code=401, detail="缺少或无效的内部服务签名令牌")


def is_trusted_internal_request(candidate: str | None, settings: Settings) -> bool:
    expected = (settings.internal_api_token or "").strip()
    return bool(expected and candidate and hmac.compare_digest(candidate.strip(), expected))


def is_admin_request(
    *,
    x_admin_key: str | None,
    authorization: str | None,
    settings: Settings,
) -> bool:
    expected = (settings.admin_api_key or "").strip()
    if not expected:
        return False
    candidate = (x_admin_key or "").strip()
    if not candidate and authorization and authorization.startswith("Bearer "):
        candidate = authorization[7:].strip()
    return bool(candidate and hmac.compare_digest(candidate, expected))


def resolve_effective_kb_ids(
    requested: list[int] | None,
    *,
    x_admin_key: str | None,
    authorization: str | None,
    x_internal_token: str | None,
    language: str | None = None,
    settings: Settings | None = None,
) -> list[int] | None:
    """公网挂件强制使用服务端固定公开 KB，管理端/内部网关请求保留原值。"""
    settings = settings or get_settings()
    trusted = is_trusted_internal_request(x_internal_token, settings) or is_admin_request(
        x_admin_key=x_admin_key,
        authorization=authorization,
        settings=settings,
    )
    if trusted:
        return requested
    pinned = settings.public_kb_ids(language)
    if pinned:
        return pinned
    if settings.app_env == "production":
        raise HTTPException(status_code=503, detail="服务端未配置 PUBLIC_WIDGET_KB_IDS，公开问答暂不可用")
    return requested


def require_admin_key(
    *,
    x_admin_key: str | None,
    authorization: str | None,
    settings: Settings,
) -> None:
    """管理接口鉴权：配置了密钥则恒定时间比对；未配置时 production Fail-Closed，development 仅告警一次。"""
    global _insecure_admin_warned
    expected = (settings.admin_api_key or "").strip()
    if not expected:
        if settings.app_env == "production":
            raise HTTPException(
                status_code=503,
                detail="服务未配置 ADMIN_API_KEY，生产环境已拒绝管理操作",
            )
        if not _insecure_admin_warned:
            logger.warning(
                "ADMIN_API_KEY 未配置：开发环境管理接口当前无鉴权。"
                "生产部署请设置 APP_ENV=production 与 ADMIN_API_KEY。"
            )
            _insecure_admin_warned = True
        return

    candidate = (x_admin_key or "").strip()
    if not candidate and authorization and authorization.startswith("Bearer "):
        candidate = authorization[7:].strip()
    if not candidate or not hmac.compare_digest(candidate, expected):
        raise HTTPException(status_code=401, detail="缺少或无效的管理员 API Key")


def require_widget_key(
    *,
    x_widget_key: str | None,
    x_admin_key: str | None,
    settings: Settings,
) -> None:
    """Widget 公开问答鉴权：管理员密钥可直接放行；配置了 WIDGET_API_KEY 时必须匹配。"""
    admin_key = (settings.admin_api_key or "").strip()
    if admin_key and x_admin_key and hmac.compare_digest(x_admin_key, admin_key):
        return
    expected_key = (settings.widget_api_key or "").strip()
    if not expected_key:
        if settings.app_env == "production":
            raise HTTPException(
                status_code=503,
                detail="服务未配置 WIDGET_API_KEY，生产环境已拒绝公开问答请求",
            )
        return
    if expected_key and (
        not x_widget_key or not hmac.compare_digest(x_widget_key, expected_key)
    ):
        raise HTTPException(status_code=401, detail="无效的嵌入式 Widget API Key")


def resolve_max_security_level(
    *,
    body_level: int | None,
    header_level: str | None,
    internal_token: str | None,
    settings: Settings,
    x_admin_key: str | None = None,
    authorization: str | None = None,
) -> int | None:
    """Fail-Closed 解析有效最高文档密级：
    1) 配置了 INTERNAL_API_TOKEN 时：
       - 若内部签名通过，采信 Java 网关派生的 X-Max-Security-Level（若未传则降级为 1 公开）；
       - 若为管理员直连（通过 admin_api_key），允许显式 body_level 或无限制；
       - 其余未通过内部签名的外部/Widget 请求一律强制钳制为 1（仅公开文档），彻底杜绝 Fail-Open 越权！
    2) 未配置 INTERNAL_API_TOKEN（本地单机直连模式）时：
       - 优先取合法头部/请求体密级（1..3），未传则兼容既有行为返回 None。
    """
    expected_internal = (settings.internal_api_token or "").strip()
    if expected_internal:
        if is_trusted_internal_request(internal_token, settings):
            if header_level is not None and header_level.strip().isdigit():
                return max(1, min(3, int(header_level.strip())))
            if body_level is not None:
                return max(1, min(3, int(body_level)))
            return 1
        if is_admin_request(x_admin_key=x_admin_key, authorization=authorization, settings=settings):
            return max(1, min(3, int(body_level))) if body_level is not None else None
        # Fail-Closed：配置了内部签名保护但调用方未通过签名或管理员校验，强制封顶公开级 1
        return 1

    if header_level is not None and header_level.strip().isdigit():
        return max(1, min(3, int(header_level.strip())))
    if body_level is not None:
        return max(1, min(3, int(body_level)))
    return None


def build_error_envelope(
    *,
    status_code: int,
    code: str,
    message: str,
    data: Any = None,
) -> JSONResponse:
    request_id = get_request_id()
    resp = JSONResponse(
        status_code=status_code,
        content={
            "code": code,
            "message": message,
            "data": data,
            "request_id": request_id,
        },
    )
    if request_id:
        resp.headers[REQUEST_ID_HEADER] = request_id
    return resp
