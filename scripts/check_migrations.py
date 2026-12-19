#!/usr/bin/env python3
"""HU-60 迁移双路径校验：空库完整初始化 + 旧库基线登记 + 重复执行幂等。"""

from __future__ import annotations

import os
import sys
import uuid
from urllib.parse import urlsplit, urlunsplit

import psycopg
from psycopg.rows import dict_row

from huida.db.migrations import apply_migrations


def _fail(message: str) -> None:
    print(f"[FAIL] {message}", file=sys.stderr)
    raise SystemExit(1)


def _admin_url(database_url: str) -> str:
    parts = urlsplit(database_url)
    return urlunsplit((parts.scheme, parts.netloc, "/postgres", "", ""))


def run(database_url: str) -> None:
    admin_dsn = _admin_url(database_url)
    empty_db = f"huida_migration_empty_{uuid.uuid4().hex[:8]}"

    with psycopg.connect(admin_dsn, autocommit=True) as admin:
        admin.execute(f'CREATE DATABASE "{empty_db}"')
    try:
        empty_dsn = urlunsplit((*urlsplit(database_url)[:2], f"/{empty_db}", "", ""))
        with psycopg.connect(empty_dsn, row_factory=dict_row) as conn:
            first = apply_migrations(conn)
            second = apply_migrations(conn)
            if "0001_baseline" not in first["applied"] or "0002_document_progress_and_feedback" not in first["applied"]:
                _fail(f"空库首次迁移不完整: {first}")
            if second["applied"]:
                _fail(f"空库重复迁移非幂等: {second}")
            row = conn.execute("SELECT to_regclass('public.schema_migrations') AS reg").fetchone()
            if not row or not row["reg"]:
                _fail("空库缺少 schema_migrations")
        print(f"[OK] empty-db path: {empty_db} baseline + migrations + idempotent")
    finally:
        with psycopg.connect(admin_dsn, autocommit=True) as admin:
            admin.execute(f'DROP DATABASE IF EXISTS "{empty_db}" WITH (FORCE)')

    with psycopg.connect(database_url, row_factory=dict_row) as conn:
        first = apply_migrations(conn)
        second = apply_migrations(conn)
        if second["applied"]:
            _fail(f"旧库重复迁移非幂等: {second}")
        baseline = conn.execute(
            "SELECT checksum FROM schema_migrations WHERE version='0001_baseline'"
        ).fetchone()
        if not baseline or not baseline["checksum"]:
            _fail("旧库未登记 schema.sql 基线")
        print("[OK] existing-db path: baseline recorded, repeated run idempotent")


def main() -> None:
    database_url = os.getenv("DATABASE_URL", "")
    if not database_url:
        print("[FAIL] DATABASE_URL 未设置", file=sys.stderr)
        raise SystemExit(1)
    run(database_url)
    print("[OK] HU-60 migration checks passed")


if __name__ == "__main__":
    main()
