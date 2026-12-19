#!/usr/bin/env python3
"""公网/本地冒烟测试：健康、Widget 鉴权、联系表单、蜜罐、管理员查询与 CSV。"""

from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request

BASE = os.environ.get("HUIDA_BASE_URL", "http://127.0.0.1:8001").rstrip("/")
WIDGET_KEY = os.environ.get("HUIDA_WIDGET_KEY", "")
ADMIN_KEY = os.environ.get("HUIDA_ADMIN_KEY", "")


def request(method: str, path: str, *, headers: dict[str, str] | None = None, body: dict | None = None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(BASE + path, data=data, method=method)
    req.add_header("Content-Type", "application/json")
    for key, value in (headers or {}).items():
        req.add_header(key, value)
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return resp.status, resp.read()
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read()


def check(name: str, condition: bool, detail: str = "") -> None:
    if not condition:
        print(f"[FAIL] {name} {detail}", file=sys.stderr)
        raise SystemExit(1)
    print(f"[OK] {name}")


def main() -> int:
    if not WIDGET_KEY or not ADMIN_KEY:
        print("请设置 HUIDA_WIDGET_KEY 与 HUIDA_ADMIN_KEY", file=sys.stderr)
        return 1

    status, _ = request("GET", "/api/v1/health")
    check("health 200", status == 200, f"got {status}")

    status, _ = request("POST", "/api/v1/chat", body={"question": "smoke"})
    check("chat without key rejected", status in {401, 403, 503}, f"got {status}")

    status, payload = request(
        "POST",
        "/api/v1/contact",
        headers={"X-Widget-Key": WIDGET_KEY},
        body={
            "name": "Smoke Test",
            "contact": "smoke@example.com",
            "message": "自动化冒烟测试留言",
            "consent": True,
            "source": "widget",
        },
    )
    check("contact accepted", status == 200, f"got {status} {payload[:200]}")
    request_id = json.loads(payload).get("request_id")
    check("contact request_id", isinstance(request_id, int) and request_id > 0)

    status, payload = request(
        "GET",
        "/api/v1/contact?limit=5",
        headers={"X-Admin-Key": ADMIN_KEY},
    )
    check("admin list 200", status == 200, f"got {status}")
    check("contact visible", any(item.get("id") == request_id for item in json.loads(payload)["items"]))

    status, payload = request(
        "POST",
        "/api/v1/contact",
        headers={"X-Widget-Key": WIDGET_KEY},
        body={
            "name": "Bot",
            "contact": "bot@example.com",
            "message": "spam honeypot message",
            "consent": True,
            "website": "https://spam.example",
        },
    )
    check("honeypot ignored", status == 200 and json.loads(payload).get("request_id") == 0)

    status, payload = request(
        "PATCH",
        f"/api/v1/contact/{request_id}",
        headers={"X-Admin-Key": ADMIN_KEY},
        body={"status": "in_progress"},
    )
    check("status update", status == 200, f"got {status}")

    status, payload = request("GET", "/api/v1/contact/export.csv", headers={"X-Admin-Key": ADMIN_KEY})
    check("csv export", status == 200 and b"ID" in payload, f"got {status}")
    print("冒烟测试全部通过")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
