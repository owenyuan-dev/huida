"""独立业务 FastMCP Server（Phase 2：纯异步 httpx 桥接 Java 内部签名 API，零业务表直写）。

安全边界：
- 部门权限（allowed_departments）与发起人（requester）仅由服务端可信调用上下文（ContextVar）提供，
  禁止暴露为 LLM/外部调用方可自由伪造的 Tool 参数（彻底防御 Prompt Injection 提权）；
- HTTP 入口由 InternalTokenMiddleware 校验 X-Internal-Token，未签名请求一律 401；
- 调用方通过 X-Allowed-Departments / X-User-Id / X-Request-ID / X-Thread-Id 注入可信上下文，
  请求结束后立即 reset，避免跨请求部门权限泄漏；
- 监听地址/端口/路径均可配置，Docker 内默认 0.0.0.0:8020，跨容器可达。
"""

from __future__ import annotations

import hmac
import logging
import os
from contextvars import ContextVar
from dataclasses import dataclass
from typing import Any

from mcp.server.fastmcp import FastMCP
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route
from starlette.types import ASGIApp, Receive, Scope, Send

from huida.agent.biz_client import JavaBizClient

logger = logging.getLogger(__name__)

JAVA_BIZ_BASE_URL = os.getenv("JAVA_BIZ_BASE_URL", "http://127.0.0.1:8090")
INTERNAL_API_TOKEN = os.getenv("INTERNAL_API_TOKEN", "")
MCP_HOST = os.getenv("MCP_HOST", "127.0.0.1")
MCP_PORT = int(os.getenv("MCP_PORT", "8020"))
MCP_PATH = os.getenv("MCP_PATH", "/mcp")
MCP_INTERNAL_TOKEN = os.getenv("MCP_INTERNAL_TOKEN", "").strip() or INTERNAL_API_TOKEN.strip()

INTERNAL_TOKEN_HEADER = "x-internal-token"
HEALTH_PATH = "/health"

_DEFAULT_DEPARTMENTS = ("public",)
_MAX_DEPARTMENT_COUNT = 32


@dataclass(frozen=True)
class McpCallerContext:
    """经上游网关鉴权后注入的可信调用上下文（绝不由 LLM 参数直接传入）。"""

    allowed_departments: tuple[str, ...] = _DEFAULT_DEPARTMENTS
    requester: str = "agent"
    request_id: str = ""
    thread_id: str = ""


_DEFAULT_CALLER_CTX = McpCallerContext()
_caller_ctx_var: ContextVar[McpCallerContext | None] = ContextVar(
    "huida_mcp_caller_ctx",
    default=None,
)
_biz_client: JavaBizClient | None = None

mcp = FastMCP(
    "huida-biz-tools",
    host=MCP_HOST,
    port=MCP_PORT,
    streamable_http_path=MCP_PATH,
)


def set_caller_context(ctx: McpCallerContext) -> Any:
    return _caller_ctx_var.set(ctx)


def reset_caller_context(token: Any) -> None:
    _caller_ctx_var.reset(token)


def get_caller_context() -> McpCallerContext:
    return _caller_ctx_var.get() or _DEFAULT_CALLER_CTX


def get_biz_client() -> JavaBizClient:
    global _biz_client
    if _biz_client is None:
        _biz_client = JavaBizClient(
            base_url=os.getenv("JAVA_BIZ_BASE_URL", JAVA_BIZ_BASE_URL),
            internal_token=os.getenv("INTERNAL_API_TOKEN", INTERNAL_API_TOKEN),
        )
    return _biz_client


def set_biz_client(client: JavaBizClient | None) -> None:
    """允许单测注入 Mock JavaBizClient。"""
    global _biz_client
    _biz_client = client


def _header_map(scope: Scope) -> dict[str, str]:
    return {k.decode("latin-1").lower(): v.decode("latin-1") for k, v in scope.get("headers", [])}


def _parse_departments(raw: str) -> tuple[str, ...]:
    values: list[str] = []
    for item in raw.split(","):
        value = item.strip()
        if value and value not in values:
            values.append(value)
    return tuple(values[:_MAX_DEPARTMENT_COUNT]) or _DEFAULT_DEPARTMENTS


def _safe_text(raw: str, *, limit: int = 128) -> str:
    return raw.strip()[:limit]


class InternalTokenMiddleware:
    """纯 ASGI 中间件：校验 X-Internal-Token，并把可信调用上下文注入 ContextVar。"""

    def __init__(self, app: ASGIApp, *, token: str) -> None:
        self.app = app
        self.token = (token or "").strip()

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope.get("path") == HEALTH_PATH:
            await self.app(scope, receive, send)
            return

        if not self.token:
            logger.error("MCP_INTERNAL_TOKEN 未配置，拒绝所有 MCP 请求（Fail-Closed）")
            await JSONResponse({"detail": "MCP 内部令牌未配置"}, status_code=503)(scope, receive, send)
            return

        headers = _header_map(scope)
        candidate = headers.get(INTERNAL_TOKEN_HEADER, "").strip()
        if not candidate or not hmac.compare_digest(candidate, self.token):
            logger.warning(
                "拒绝未签名 MCP 请求 path=%s request_id=%s",
                scope.get("path"),
                headers.get("x-request-id", ""),
            )
            await JSONResponse({"detail": "缺少或无效的 X-Internal-Token"}, status_code=401)(scope, receive, send)
            return

        ctx = McpCallerContext(
            allowed_departments=_parse_departments(headers.get("x-allowed-departments", "")),
            requester=_safe_text(headers.get("x-user-id") or headers.get("x-requester") or "agent"),
            request_id=_safe_text(headers.get("x-request-id", "")),
            thread_id=_safe_text(headers.get("x-thread-id", "")),
        )
        token_ctx = set_caller_context(ctx)
        try:
            await self.app(scope, receive, send)
        finally:
            reset_caller_context(token_ctx)


async def health_endpoint(_request: Request) -> JSONResponse:
    return JSONResponse({"status": "ok", "server": "huida-mcp"})


def build_http_app() -> ASGIApp:
    """构建带内部令牌中间件与健康检查的 MCP HTTP 应用。"""
    app: Starlette = mcp.streamable_http_app()
    app.router.routes.insert(0, Route(HEALTH_PATH, health_endpoint, methods=["GET"]))
    return InternalTokenMiddleware(app, token=MCP_INTERNAL_TOKEN)


@mcp.tool()
async def get_order_detail(order_no: str) -> dict[str, Any]:
    """按订单号查询当前员工有权访问部门的订单与关联商品详情。"""
    ctx = get_caller_context()
    return await get_biz_client().get_order_detail(
        order_no=order_no,
        allowed_departments=ctx.allowed_departments,
        request_id=ctx.request_id,
    )


@mcp.tool()
async def check_inventory(keyword: str, limit: int = 20) -> dict[str, Any]:
    """按关键词查询当前员工有权访问部门的商品/备件库存。"""
    ctx = get_caller_context()
    return await get_biz_client().check_inventory(
        keyword=keyword,
        allowed_departments=ctx.allowed_departments,
        limit=limit,
        request_id=ctx.request_id,
    )


@mcp.tool()
async def create_refund_draft(
    order_no: str,
    reason: str,
    policy_citation: str = "",
) -> dict[str, Any]:
    """调用 Java 悲观锁退款接口发起退款草稿（小额直退；大额 >= 200 元落盘待审批单并返回 approvalId）。"""
    ctx = get_caller_context()
    return await get_biz_client().create_refund_draft(
        order_no=order_no,
        reason=reason,
        allowed_departments=ctx.allowed_departments,
        thread_id=ctx.thread_id,
        policy_citation=policy_citation,
        requester=ctx.requester,
        request_id=ctx.request_id,
    )


if __name__ == "__main__":
    import uvicorn

    logging.basicConfig(level=os.getenv("MCP_LOG_LEVEL", "INFO"))
    uvicorn.run(build_http_app(), host=MCP_HOST, port=MCP_PORT)
