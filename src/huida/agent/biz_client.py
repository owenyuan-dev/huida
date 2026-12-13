"""异步 HTTP 桥接客户端：供 FastMCP Server 与 LangGraph Agent 节点调用 Java 内部签名业务 API。

严禁 Python 侧直写业务表（orders / approval_tasks）；一切订单/库存/退款草稿操作均经本客户端
携带 X-Internal-Token、X-Allowed-Departments 与 X-Request-ID 调用 Java /internal/v1/* 接口。
"""

from __future__ import annotations

import logging
import urllib.parse
from collections.abc import Sequence
from typing import Any

import httpx

from huida.observability.logging import get_request_id

logger = logging.getLogger(__name__)

_DEFAULT_TIMEOUT = httpx.Timeout(connect=3.0, read=10.0, write=5.0, pool=3.0)


def normalize_departments_header(allowed_departments: Sequence[str] | str) -> str:
    if isinstance(allowed_departments, str):
        items = [part.strip() for part in allowed_departments.split(",") if part.strip()]
    else:
        items = [str(part).strip() for part in allowed_departments if str(part).strip()]
    return ",".join(items) if items else "public"


class JavaBizClient:
    """复用连接池的异步 Java 业务服务桥接客户端（支持注入自定义 httpx.AsyncClient 用于离线单测）。"""

    def __init__(
        self,
        *,
        base_url: str,
        internal_token: str,
        client: httpx.AsyncClient | None = None,
        timeout: httpx.Timeout = _DEFAULT_TIMEOUT,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.internal_token = internal_token.strip()
        self._external_client = client is not None
        self._client = client or httpx.AsyncClient(
            base_url=self.base_url,
            timeout=timeout,
            limits=httpx.Limits(max_connections=32, max_keepalive_connections=16),
        )

    async def aclose(self) -> None:
        if not self._external_client:
            await self._client.aclose()

    def _headers(
        self,
        *,
        allowed_departments: Sequence[str] | str,
        request_id: str = "",
    ) -> dict[str, str]:
        rid = (request_id or "").strip() or get_request_id()
        headers = {
            "X-Allowed-Departments": normalize_departments_header(allowed_departments),
            "Accept": "application/json",
        }
        if self.internal_token:
            headers["X-Internal-Token"] = self.internal_token
        if rid:
            headers["X-Request-ID"] = rid
        return headers

    @staticmethod
    def _extract_error_message(resp: httpx.Response) -> str:
        try:
            body = resp.json()
            if isinstance(body, dict):
                return str(body.get("message") or body.get("detail") or f"HTTP {resp.status_code}")
        except Exception:
            pass
        return f"业务服务返回错误 HTTP {resp.status_code}"

    @staticmethod
    def _safe_json_dict(resp: httpx.Response, *, fallback_key: str = "ok") -> dict[str, Any]:
        try:
            parsed = resp.json()
            if isinstance(parsed, dict):
                return dict(parsed)
        except Exception:
            pass
        return {fallback_key: False, "message": f"业务服务返回非 JSON 响应 (HTTP {resp.status_code})"}

    async def get_order_detail(
        self,
        *,
        order_no: str,
        allowed_departments: Sequence[str] | str,
        request_id: str = "",
    ) -> dict[str, Any]:
        safe_order_no = urllib.parse.quote(order_no.strip()[:40], safe="")
        if not safe_order_no:
            return {"found": False, "message": "订单号不能为空"}
        try:
            resp = await self._client.get(
                f"{self.base_url}/internal/v1/orders/{safe_order_no}",
                headers=self._headers(allowed_departments=allowed_departments, request_id=request_id),
            )
        except httpx.TimeoutException:
            return {"found": False, "error": "UPSTREAM_TIMEOUT", "message": "查询订单超时，请稍后重试"}
        except httpx.HTTPError as exc:
            logger.warning("JavaBizClient get_order_detail transport error: %s", exc.__class__.__name__)
            return {"found": False, "error": "UPSTREAM_UNAVAILABLE", "message": "业务服务暂时不可用"}

        if resp.status_code == 200:
            return self._safe_json_dict(resp, fallback_key="found")
        if resp.status_code == 404:
            return {"found": False, "message": self._extract_error_message(resp)}
        return {
            "found": False,
            "status_code": resp.status_code,
            "message": self._extract_error_message(resp),
        }

    async def check_inventory(
        self,
        *,
        keyword: str,
        allowed_departments: Sequence[str] | str,
        limit: int = 20,
        request_id: str = "",
    ) -> dict[str, Any]:
        safe_limit = max(1, min(100, int(limit)))
        try:
            resp = await self._client.get(
                f"{self.base_url}/internal/v1/products/inventory",
                params={"keyword": keyword.strip()[:64], "limit": safe_limit},
                headers=self._headers(allowed_departments=allowed_departments, request_id=request_id),
            )
        except httpx.TimeoutException:
            return {"items": [], "count": 0, "error": "UPSTREAM_TIMEOUT", "message": "查询库存超时"}
        except httpx.HTTPError as exc:
            logger.warning("JavaBizClient check_inventory transport error: %s", exc.__class__.__name__)
            return {"items": [], "count": 0, "error": "UPSTREAM_UNAVAILABLE", "message": "业务服务暂时不可用"}

        if resp.status_code == 200:
            data = self._safe_json_dict(resp)
            if "items" not in data:
                return {"items": [], "count": 0, "message": data.get("message", "业务服务返回格式异常")}
            return data
        return {
            "items": [],
            "count": 0,
            "status_code": resp.status_code,
            "message": self._extract_error_message(resp),
        }

    async def create_refund_draft(
        self,
        *,
        order_no: str,
        reason: str,
        allowed_departments: Sequence[str] | str,
        thread_id: str = "",
        policy_citation: str = "",
        requester: str = "agent",
        request_id: str = "",
    ) -> dict[str, Any]:
        clean_order_no = order_no.strip()[:40]
        if not clean_order_no:
            return {"ok": False, "message": "订单号不能为空"}
        payload = {
            "orderNo": clean_order_no,
            "reason": (reason.strip() or "用户申请售后退款")[:500],
            "threadId": thread_id.strip()[:128],
            "policyCitation": policy_citation.strip()[:2000],
            "requester": (requester.strip() or "agent")[:64],
        }
        try:
            resp = await self._client.post(
                f"{self.base_url}/internal/v1/refunds/draft",
                json=payload,
                headers=self._headers(allowed_departments=allowed_departments, request_id=request_id),
            )
        except httpx.TimeoutException:
            return {"ok": False, "error": "UPSTREAM_TIMEOUT", "message": "发起退款请求超时，请稍后重试"}
        except httpx.HTTPError as exc:
            logger.warning("JavaBizClient create_refund_draft transport error: %s", exc.__class__.__name__)
            return {"ok": False, "error": "UPSTREAM_UNAVAILABLE", "message": "业务服务暂时不可用"}

        if resp.status_code == 200:
            return self._safe_json_dict(resp, fallback_key="ok")
        return {
            "ok": False,
            "status_code": resp.status_code,
            "message": self._extract_error_message(resp),
        }
