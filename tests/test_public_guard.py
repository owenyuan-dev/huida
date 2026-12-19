"""公网配额：窗口计数与 429 行为。"""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from huida.api import public_guard
from huida.config import Settings


class _FakeRedis:
    def __init__(self) -> None:
        self.counts: dict[str, int] = {}
        self.expires: dict[str, int] = {}

    async def incr(self, key: str) -> int:
        self.counts[key] = self.counts.get(key, 0) + 1
        return self.counts[key]

    async def expire(self, key: str, ttl: int) -> None:
        self.expires[key] = ttl


@pytest.mark.asyncio
async def test_hit_raises_after_limit() -> None:
    fake = _FakeRedis()
    await public_guard._hit(fake, "k", 2, 60)
    await public_guard._hit(fake, "k", 2, 60)
    with pytest.raises(HTTPException) as exc:
        await public_guard._hit(fake, "k", 2, 60)
    assert exc.value.status_code == 429
    assert fake.expires["k"] == 60


@pytest.mark.asyncio
async def test_enforce_contact_hourly_quota(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = _FakeRedis()
    settings = Settings(contact_hourly_quota_per_ip=1, redis_url="redis://example")
    monkeypatch.setattr(public_guard, "get_settings", lambda: settings)
    monkeypatch.setattr(public_guard, "_get_redis", lambda _settings: fake)
    request = SimpleNamespace(headers={"x-forwarded-for": "203.0.113.9"}, client=SimpleNamespace(host="127.0.0.1"))
    await public_guard.enforce_public_quota(request, kind="contact")
    with pytest.raises(HTTPException):
        await public_guard.enforce_public_quota(request, kind="contact")
