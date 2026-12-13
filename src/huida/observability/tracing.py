"""离线友好可观测与审计追踪模块：支持内网自托管 Langfuse 惰性接入与零外网静默降级。"""

from __future__ import annotations

import importlib.util
import json
import logging
import re
from collections import deque
from dataclasses import dataclass, field
from typing import Any

from huida.config import Settings
from huida.observability.logging import get_request_id, sanitize_log_payload

logger = logging.getLogger(__name__)
audit_logger = logging.getLogger("huida.audit")

_AUTH_SCHEME_RE = re.compile(r"((?:Bearer|Basic)\s+)[A-Za-z0-9._~+/=-]{6,}", re.IGNORECASE)
_HEADER_SECRET_RE = re.compile(
    r"((?:x-admin-key|x-internal-token|x-widget-key)\s*[:=]\s*)[^\s,;\"']+",
    re.IGNORECASE,
)
_SECRET_TOKEN_RE = re.compile(r"(?<![A-Za-z0-9])(?:sk-|pk-|eyJ)[A-Za-z0-9._-]{8,}")


def _redact_text(text: str) -> str:
    masked = _AUTH_SCHEME_RE.sub(r"\1***REDACTED***", text)
    masked = _HEADER_SECRET_RE.sub(r"\1***REDACTED***", masked)
    return _SECRET_TOKEN_RE.sub("***REDACTED***", masked)


def _redact_recursive(value: Any) -> Any:
    if isinstance(value, str):
        return _redact_text(value)[:500]
    if isinstance(value, dict):
        sanitized = sanitize_log_payload(value)
        return {k: _redact_recursive(v) for k, v in sanitized.items()}
    if isinstance(value, (list, tuple)):
        return [_redact_recursive(item) for item in value]
    return value


@dataclass(frozen=True)
class TracingStatus:
    """描述当前可观测后端激活状态（用于健康检查与诊断）。"""

    backend: str
    langfuse_enabled: bool
    langfuse_host: str = ""
    reason: str = ""


@dataclass
class AuditTracer:
    """统一封装 Langfuse 惰性 CallbackHandler 与本地脱敏结构化审计日志。"""

    settings: Settings
    _max_recent: int = 200
    _recent_events: deque[dict[str, Any]] = field(init=False, repr=False)

    def __post_init__(self) -> None:
        self._recent_events = deque(maxlen=max(1, int(self._max_recent)))

    def is_langfuse_configured(self) -> bool:
        return bool(
            (self.settings.langfuse_public_key or "").strip()
            and (self.settings.langfuse_secret_key or "").strip()
        )

    def build_langfuse_callback(
        self,
        *,
        trace_name: str,
        user_id: str = "anonymous",
        session_id: str = "",
        request_id: str = "",
        tags: list[str] | None = None,
    ) -> Any | None:
        """惰性创建 Langfuse CallbackHandler；未配置或离线不可达时静默返回 None，绝不阻断业务。"""
        if not self.is_langfuse_configured():
            return None
        try:
            from langfuse.langchain import CallbackHandler  # type: ignore[import-untyped]
        except Exception:
            try:
                from langfuse.callback import CallbackHandler  # type: ignore[import-untyped,no-redef]
            except Exception as exc:
                logger.info(
                    "Langfuse SDK unavailable (%s); degrading to local structured audit log.",
                    exc.__class__.__name__,
                )
                return None

        host = (self.settings.langfuse_host or "").strip() or "http://127.0.0.1:3000"
        kwargs: dict[str, Any] = {
            "public_key": self.settings.langfuse_public_key.strip(),
            "secret_key": self.settings.langfuse_secret_key.strip(),
            "host": host,
            "trace_name": trace_name,
            "user_id": user_id,
            "session_id": session_id or None,
            "tags": tags or ["huida"],
            "metadata": {"request_id": request_id or get_request_id()},
        }
        try:
            return CallbackHandler(**kwargs)
        except TypeError:
            try:
                return CallbackHandler(
                    public_key=self.settings.langfuse_public_key.strip(),
                    secret_key=self.settings.langfuse_secret_key.strip(),
                    host=host,
                )
            except Exception as exc:
                logger.warning(
                    "Langfuse CallbackHandler init failed (%s); degrading to local audit log.",
                    exc.__class__.__name__,
                )
                return None
        except Exception as exc:
            logger.warning(
                "Langfuse CallbackHandler init failed (%s); degrading to local audit log.",
                exc.__class__.__name__,
            )
            return None

    def langgraph_callbacks(
        self,
        *,
        trace_name: str,
        user_id: str = "anonymous",
        session_id: str = "",
        request_id: str = "",
        tags: list[str] | None = None,
    ) -> list[Any]:
        cb = self.build_langfuse_callback(
            trace_name=trace_name,
            user_id=user_id,
            session_id=session_id,
            request_id=request_id,
            tags=tags,
        )
        return [cb] if cb is not None else []

    def status(self) -> TracingStatus:
        """无副作用探测可观测状态（不实例化外部客户端，避免健康检查泄漏线程/连接池）。"""
        if not self.is_langfuse_configured():
            return TracingStatus(
                backend="local_audit",
                langfuse_enabled=False,
                reason="langfuse_keys_not_configured",
            )
        host = (self.settings.langfuse_host or "").strip() or "http://127.0.0.1:3000"
        has_sdk = (
            importlib.util.find_spec("langfuse.langchain") is not None
            or importlib.util.find_spec("langfuse.callback") is not None
        )
        if not has_sdk:
            return TracingStatus(
                backend="local_audit_degraded",
                langfuse_enabled=False,
                langfuse_host=host,
                reason="langfuse_sdk_not_installed",
            )
        return TracingStatus(
            backend="langfuse+local_audit",
            langfuse_enabled=True,
            langfuse_host=host,
            reason="ok",
        )

    def record_event(
        self,
        event: str,
        *,
        user_id: str = "anonymous",
        thread_id: str = "",
        request_id: str = "",
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """写入递归脱敏后的本地结构化审计记录，离线环境下同样保障全链路可追溯。"""
        safe_meta = _redact_recursive(dict(metadata or {}))
        entry: dict[str, Any] = {
            "event": event,
            "request_id": request_id or get_request_id() or "-",
            "user_id": user_id or "anonymous",
            "thread_id": thread_id,
            "metadata": safe_meta,
        }
        self._recent_events.append(entry)
        audit_logger.info(json.dumps(entry, ensure_ascii=False, default=str))
        return entry

    @property
    def recent_events(self) -> list[dict[str, Any]]:
        return list(self._recent_events)
