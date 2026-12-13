"""全链路 X-Request-ID ContextVar 与结构化脱敏 JSON 日志工具。"""

from __future__ import annotations

import json
import logging
from contextvars import ContextVar
from datetime import UTC, datetime
from typing import Any

_request_id_var: ContextVar[str] = ContextVar("huida_request_id", default="")

SENSITIVE_KEY_FRAGMENTS = (
    "authorization",
    "password",
    "secret",
    "token",
    "api_key",
    "apikey",
    "x-admin-key",
    "x-widget-key",
    "x-internal-token",
)


def get_request_id() -> str:
    return _request_id_var.get()


def set_request_id(request_id: str) -> Any:
    return _request_id_var.set(request_id)


def reset_request_id(token: Any) -> None:
    _request_id_var.reset(token)


def sanitize_log_payload(payload: dict[str, Any]) -> dict[str, Any]:
    """递归脱敏日志字典中的敏感字段，严禁明文凭证进入日志输出。"""
    sanitized: dict[str, Any] = {}
    for key, value in payload.items():
        lowered = key.lower()
        if any(frag in lowered for frag in SENSITIVE_KEY_FRAGMENTS):
            sanitized[key] = "***REDACTED***"
        elif isinstance(value, dict):
            sanitized[key] = sanitize_log_payload(value)
        else:
            sanitized[key] = value
    return sanitized


def format_structured_log(event: str, **fields: Any) -> str:
    """生成单行 JSON 结构化日志字符串（自动附加 UTC 时间戳与 request_id）。"""
    record: dict[str, Any] = {
        "ts": datetime.now(UTC).isoformat(),
        "event": event,
        "request_id": fields.pop("request_id", None) or get_request_id(),
    }
    record.update(sanitize_log_payload(fields))
    return json.dumps(record, ensure_ascii=False, default=str)


def log_access(
    logger: logging.Logger,
    *,
    method: str,
    path: str,
    status: int,
    duration_ms: int,
    user_id: str = "",
    extra: dict[str, Any] | None = None,
) -> None:
    payload: dict[str, Any] = {
        "method": method,
        "path": path,
        "status": status,
        "duration_ms": duration_ms,
    }
    if user_id:
        payload["user_id"] = user_id
    if extra:
        payload.update(extra)
    logger.info(format_structured_log("http_access", **payload))
