"""独立业务 FastMCP Server（Phase 2：纯异步 httpx 桥接 Java 内部签名 API，零业务表直写）。

安全边界：
- 部门权限（allowed_departments）与发起人（requester）仅由服务端可信调用上下文（ContextVar）提供，
  禁止暴露为 LLM/外部调用方可自由伪造的 Tool 参数（彻底防御 Prompt Injection 提权）；
- 仅在受控内网回环/服务间网络监听，向下游 Java /internal/v1/* 传递 X-Internal-Token。
"""

from __future__ import annotations

import os
from contextvars import ContextVar
from dataclasses import dataclass
from typing import Any

from mcp.server.fastmcp import FastMCP

from huida.agent.biz_client import JavaBizClient

JAVA_BIZ_BASE_URL = os.getenv("JAVA_BIZ_BASE_URL", "http://127.0.0.1:8090")
INTERNAL_API_TOKEN = os.getenv("INTERNAL_API_TOKEN", "")


@dataclass(frozen=True)
class McpCallerContext:
    """经上游网关鉴权后注入的可信调用上下文（绝不由 LLM 参数直接传入）。"""

    allowed_departments: tuple[str, ...] = ("public",)
    requester: str = "agent"
    request_id: str = ""
    thread_id: str = ""


_DEFAULT_CALLER_CTX = McpCallerContext()
_caller_ctx_var: ContextVar[McpCallerContext | None] = ContextVar(
    "huida_mcp_caller_ctx",
    default=None,
)
_biz_client: JavaBizClient | None = None

mcp = FastMCP("huida-biz-tools", host="127.0.0.1", port=int(os.getenv("MCP_PORT", "8020")))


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
    mcp.run(transport="streamable-http")
