"""公网接口轻量配额：基于 Redis 的按 IP / 全局窗口计数，Redis 不可用时降级放行。"""

from __future__ import annotations

import logging
from datetime import UTC, datetime

import redis.asyncio as redis_asyncio
from fastapi import HTTPException, Request

from huida.config import Settings, get_settings
from huida.observability.metrics import RATE_LIMIT_REJECTIONS_TOTAL

logger = logging.getLogger("huida.public_guard")

_client: redis_asyncio.Redis | None = None
_client_url: str = ""


def _get_redis(settings: Settings) -> redis_asyncio.Redis | None:
    global _client, _client_url
    url = settings.redis_url.strip()
    if not url:
        return None
    if _client is None or _client_url != url:
        _client = redis_asyncio.Redis.from_url(url, socket_timeout=0.4, socket_connect_timeout=0.4)
        _client_url = url
    return _client


def client_ip(request: Request | None, settings: Settings | None = None) -> str:
    """优先取反向代理写入的真实 IP；API 仅监听内网时可信。"""
    if request is None:
        return "unknown"
    settings = settings or get_settings()
    if settings.trust_proxy_headers:
        forwarded = (request.headers.get("x-forwarded-for") or "").split(",")[0].strip()
        if forwarded:
            return forwarded
        real_ip = (request.headers.get("x-real-ip") or "").strip()
        if real_ip:
            return real_ip
    return request.client.host if request.client else "unknown"


async def _hit(redis_client: redis_asyncio.Redis, key: str, limit: int, ttl_seconds: int) -> None:
    count = int(await redis_client.incr(key))
    if count == 1:
        await redis_client.expire(key, ttl_seconds)
    if limit > 0 and count > limit:
        raise HTTPException(status_code=429, detail="请求过于频繁，请稍后再试")


async def enforce_public_quota(request: Request, *, kind: str = "chat") -> None:
    """按业务类型执行窗口配额；管理员/内部请求由调用方自行跳过。"""
    settings = get_settings()
    try:
        redis_client = _get_redis(settings)
    except Exception as exc:  # noqa: BLE001
        logger.warning("Redis client init failed, fail-open: %s", exc)
        return
    if redis_client is None:
        return

    now = datetime.now(UTC)
    ip = client_ip(request, settings)
    try:
        if kind == "contact":
            window = now.strftime("%Y%m%d%H")
            await _hit(
                redis_client,
                f"huida:quota:contact:ip:{ip}:{window}",
                settings.contact_hourly_quota_per_ip,
                7200,
            )
            return

        window = now.strftime("%Y%m%d")
        await _hit(
            redis_client,
            f"huida:quota:chat:ip:{ip}:{window}",
            settings.public_daily_quota_per_ip,
            172800,
        )
        await _hit(
            redis_client,
            f"huida:quota:chat:global:{window}",
            settings.public_daily_quota_global,
            172800,
        )
    except HTTPException:
        RATE_LIMIT_REJECTIONS_TOTAL.labels(kind=kind).inc()
        raise
    except Exception as exc:  # noqa: BLE001
        logger.warning("Redis quota check unavailable, fail-open: %s", exc)
