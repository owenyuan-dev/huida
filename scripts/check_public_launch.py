#!/usr/bin/env python3
"""公网上线资产静态校验：CI 与本地 preflight 共用，零第三方依赖。"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

REQUIRED_FILES = [
    "docker-compose.prod.yml",
    "infra/Caddyfile",
    "infra/init-readonly-role.sh",
    "scripts/deploy_prod.sh",
    "scripts/backup_pg.sh",
    "scripts/sync_docs.py",
    "scripts/smoke_test.py",
    ".env.production.example",
    "docs/public-launch-runbook.md",
    "docs/public-launch-runbook.zh-CN.md",
]

REQUIRED_ENV = [
    "KB_DOMAIN",
    "POSTGRES_PASSWORD",
    "READONLY_DB_PASSWORD",
    "GATEWAY_JWT_SECRET",
    "INTERNAL_API_TOKEN",
    "ADMIN_API_KEY",
    "WIDGET_API_KEY",
    "CORS_ORIGINS",
    "PUBLIC_WIDGET_KB_IDS",
    "TELEGRAM_BOT_TOKEN",
    "TELEGRAM_CHAT_ID",
]


def fail(message: str) -> None:
    print(f"[FAIL] {message}", file=sys.stderr)
    raise SystemExit(1)


def main() -> int:
    for relative in REQUIRED_FILES:
        if not (ROOT / relative).is_file():
            fail(f"缺少文件 {relative}")

    env_text = (ROOT / ".env.production.example").read_text(encoding="utf-8")
    env_keys = set(re.findall(r"^([A-Z0-9_]+)=", env_text, flags=re.MULTILINE))
    missing = [key for key in REQUIRED_ENV if key not in env_keys]
    if missing:
        fail("缺少环境变量示例: " + ", ".join(missing))

    cors = re.search(r"^CORS_ORIGINS=(.*)$", env_text, flags=re.MULTILINE)
    if not cors or "*" in cors.group(1):
        fail("CORS_ORIGINS 示例必须是明确白名单")

    caddy = (ROOT / "infra/Caddyfile").read_text(encoding="utf-8")
    if "reverse_proxy web:80" not in caddy or "flush_interval -1" not in caddy:
        fail("Caddyfile 缺少 web:80 反代或 SSE 零缓冲配置")
    if "internal" not in caddy or 'respond "Forbidden" 403' not in caddy:
        fail("Caddyfile 缺少 /internal/* 边缘阻断规则")

    nginx = (ROOT / "web/nginx.conf").read_text(encoding="utf-8")
    if "internal" not in nginx or "return 403" not in nginx:
        fail("nginx.conf 缺少 /internal/* 边缘阻断规则")

    compose = (ROOT / "docker-compose.prod.yml").read_text(encoding="utf-8")
    for token in ("caddy:", "GATEWAY_JWT_SECRET", "PUBLIC_WIDGET_KB_IDS_ZH", "READONLY_DB_PASSWORD"):
        if token not in compose:
            fail(f"docker-compose.prod.yml 缺少 {token}")

    print("公网上线资产校验通过")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
