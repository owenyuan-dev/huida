"""仓储基础设施：连接池、连接配置与缓存键。"""

from __future__ import annotations

import threading
from typing import Any

from pgvector.psycopg import register_vector
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool
from rank_bm25 import BM25Okapi


class BaseRepository:
    """连接池与进程内 BM25 缓存状态的基类。"""

    def __init__(
        self,
        database_url: str,
        *,
        pool_min_size: int = 2,
        pool_max_size: int = 20,
    ) -> None:
        self.database_url = database_url
        self.pool = ConnectionPool(
            conninfo=database_url,
            min_size=max(1, int(pool_min_size)),
            max_size=max(1, int(pool_max_size)),
            configure=self._configure_connection,
            open=False,
        )
        # bm25_backend: 'paradedb_modern' | 'paradedb_legacy' | 'python_jieba'
        self.bm25_backend: str = "python_jieba"
        self._bm25_lock = threading.Lock()
        self._bm25_cache: dict[str, tuple[list[dict[str, Any]], BM25Okapi]] = {}

    @staticmethod
    def _configure_connection(conn: Any) -> None:
        conn.row_factory = dict_row
        try:
            register_vector(conn)
        except Exception:
            # 首次建表前 vector 扩展可能尚未安装，init_schema 后会生效
            pass

    def open(self) -> None:
        self.pool.open(wait=True)

    def close(self) -> None:
        self.pool.close()

    @staticmethod
    def _kb_ids_cache_key(
        kb_ids: list[int] | None,
        max_security_level: int | None = None,
        allowed_departments: list[str] | None = None,
    ) -> str | None:
        if kb_ids is None:
            base = "__all__"
        elif not kb_ids:
            return None
        else:
            base = ",".join(str(i) for i in sorted(set(kb_ids)))
        suffixes: list[str] = []
        if max_security_level is not None:
            suffixes.append(f"sec{int(max_security_level)}")
        if allowed_departments is not None and "*" not in allowed_departments:
            depts = ",".join(sorted({d.strip() for d in allowed_departments if d.strip()}))
            suffixes.append(f"dept={depts}")
        return f"{base}:{':'.join(suffixes)}" if suffixes else base
