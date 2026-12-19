"""极简版本化数据库迁移：schema.sql 基线 + migrations/NNNN_*.sql + 校验和。"""

from __future__ import annotations

import hashlib
import logging
from pathlib import Path
from typing import Any

from huida.db.repository_common import SCHEMA_SQL_PATH

logger = logging.getLogger(__name__)

MIGRATIONS_DIR = Path(__file__).with_name("migrations")
BASELINE_VERSION = "0001_baseline"
_ADVISORY_LOCK_KEY = 0x68756964  # "huid"


def checksum(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _ensure_table(conn: Any) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS schema_migrations (
            version    VARCHAR(64) PRIMARY KEY,
            checksum   VARCHAR(64) NOT NULL,
            applied_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
        )
        """
    )
    conn.commit()


def _applied_checksum(conn: Any, version: str) -> str | None:
    row = conn.execute("SELECT checksum FROM schema_migrations WHERE version = %s", (version,)).fetchone()
    return str(row["checksum"]) if row else None


def _record(conn: Any, version: str, digest: str) -> None:
    conn.execute(
        "INSERT INTO schema_migrations (version, checksum) VALUES (%s, %s) ON CONFLICT (version) DO NOTHING",
        (version, digest),
    )
    conn.commit()


def _knowledge_base_table_exists(conn: Any) -> bool:
    row = conn.execute("SELECT to_regclass('public.knowledge_bases') AS reg").fetchone()
    return bool(row and row.get("reg"))


def apply_migrations(conn: Any, *, schema_path: Path = SCHEMA_SQL_PATH) -> dict[str, Any]:
    """应用基线 + 后续迁移，返回本次应用列表；重复执行幂等，校验和不一致直接失败。"""
    applied: list[str] = []
    conn.execute("SELECT pg_advisory_lock(%s)", (_ADVISORY_LOCK_KEY,))
    try:
        _ensure_table(conn)
        schema_text = schema_path.read_text(encoding="utf-8")
        baseline_digest = checksum(schema_text)
        recorded = _applied_checksum(conn, BASELINE_VERSION)
        if recorded is not None:
            if recorded != baseline_digest:
                raise RuntimeError(
                    "schema.sql 校验和与 schema_migrations 基线不一致，请通过新迁移文件变更结构"
                )
        else:
            if not _knowledge_base_table_exists(conn):
                conn.execute(schema_text)
                conn.commit()
            _record(conn, BASELINE_VERSION, baseline_digest)
            applied.append(BASELINE_VERSION)

        for path in sorted(MIGRATIONS_DIR.glob("*.sql")):
            version = path.stem
            text = path.read_text(encoding="utf-8")
            digest = checksum(text)
            recorded = _applied_checksum(conn, version)
            if recorded is not None:
                if recorded != digest:
                    raise RuntimeError(f"迁移 {version} 校验和不一致，疑似被修改")
                continue
            conn.execute(text)
            _record(conn, version, digest)
            applied.append(version)

        return {"applied": applied, "baseline": _applied_checksum(conn, BASELINE_VERSION) is not None}
    finally:
        try:
            conn.execute("SELECT pg_advisory_unlock(%s)", (_ADVISORY_LOCK_KEY,))
            conn.commit()
        except Exception:
            logger.warning("Failed to release migration advisory lock", exc_info=True)
