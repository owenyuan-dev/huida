"""云端模型接口通用指数退避重试工具，应对 429 限流与瞬时网络抖动。"""

from __future__ import annotations

import logging
import random
import time
from collections.abc import Callable

import httpx

logger = logging.getLogger(__name__)

_RETRYABLE_STATUS_CODES = {408, 429, 500, 502, 503, 504}


def is_retryable(exc: Exception) -> bool:
    if isinstance(exc, (httpx.TimeoutException, httpx.ConnectError, httpx.RemoteProtocolError, TimeoutError, ConnectionError)):
        return True
    status = getattr(exc, "status_code", None)
    if status is None and hasattr(exc, "response"):
        status = getattr(exc.response, "status_code", None)
    if isinstance(status, int) and status in _RETRYABLE_STATUS_CODES:
        return True
    name = type(exc).__name__
    return name in {"RateLimitError", "APITimeoutError", "APIConnectionError", "InternalServerError"}


def retry_on_transient[T](
    fn: Callable[[], T],
    *,
    max_attempts: int = 3,
    base_delay: float = 0.6,
    op_name: str = "provider_call",
) -> T:
    """对瞬时限流或网络异常执行最多 max_attempts 次带抖动指数退避重试。"""
    last_exc: Exception | None = None
    for attempt in range(1, max_attempts + 1):
        try:
            return fn()
        except Exception as exc:
            last_exc = exc
            if attempt >= max_attempts or not is_retryable(exc):
                raise
            delay = base_delay * (2 ** (attempt - 1)) + random.uniform(0.0, 0.25)
            logger.warning("%s failed (attempt %d/%d): %s; retrying in %.2fs", op_name, attempt, max_attempts, exc, delay)
            time.sleep(delay)
    assert last_exc is not None
    raise last_exc


# 兼容既有内部引用
_is_retryable = is_retryable
