"""ParadeDB / PostgreSQL 数据访问层，封装建表、CRUD 及双路混合检索（支持自动降级）。"""

from __future__ import annotations

import json
import logging
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import jieba
from pgvector.psycopg import register_vector
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool
from rank_bm25 import BM25Okapi

logger = logging.getLogger(__name__)

SCHEMA_SQL_PATH = Path(__file__).with_name("schema.sql")


@dataclass
class CandidateChunk:
    """检索候选子块及其各阶段打分明细（支撑消融实验与调试台可视化）。"""

    chunk_id: int
    parent_id: int
    doc_id: int
    kb_id: int
    filename: str
    page_no: int
    heading_path: str
    content: str
    contextual_prefix: str
    parent_content: str
    dense_rank: int | None = None
    dense_score: float | None = None
    bm25_rank: int | None = None
    bm25_score: float | None = None
    rrf_score: float | None = None
    rerank_score: float | None = None


class DatabaseRepository:
    """单库一体化仓储：管理 pgvector HNSW 与 ParadeDB pg_search（含 Python BM25 兜底）。"""

    def __init__(self, database_url: str) -> None:
        self.database_url = database_url
        self.pool = ConnectionPool(
            conninfo=database_url,
            min_size=1,
            max_size=10,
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

    def init_schema(self) -> dict[str, Any]:
        """初始化核心表、pgvector 索引以及 ParadeDB 中文 BM25 索引。"""
        schema_sql = SCHEMA_SQL_PATH.read_text(encoding="utf-8")
        with self.pool.connection() as conn:
            conn.execute(schema_sql)
            # 兼容既有库平滑迁移大 PDF 进度字段与闭环反馈字段
            conn.execute("ALTER TABLE documents ADD COLUMN IF NOT EXISTS processed_pages INT NOT NULL DEFAULT 0;")
            conn.execute("ALTER TABLE documents ADD COLUMN IF NOT EXISTS ocr_pages INT NOT NULL DEFAULT 0;")
            conn.execute("ALTER TABLE documents ADD COLUMN IF NOT EXISTS storage_path TEXT DEFAULT '';")
            conn.execute("ALTER TABLE documents ADD COLUMN IF NOT EXISTS security_level SMALLINT NOT NULL DEFAULT 1;")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_documents_kb_hash ON documents(kb_id, file_hash);")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_documents_kb_security ON documents(kb_id, security_level);")
            conn.execute("ALTER TABLE qa_logs ADD COLUMN IF NOT EXISTS feedback SMALLINT NOT NULL DEFAULT 0;")
            conn.execute("ALTER TABLE qa_logs ADD COLUMN IF NOT EXISTS feedback_note TEXT DEFAULT '';")
            conn.execute("ALTER TABLE qa_logs ADD COLUMN IF NOT EXISTS resolved_status VARCHAR(24) NOT NULL DEFAULT 'open';")
            conn.commit()
            register_vector(conn)

            # 探测并初始化 ParadeDB pg_search 中文分词索引
            self.bm25_backend = self._setup_paradedb_bm25(conn)

            # 确保存在默认知识库
            conn.execute(
                """
                INSERT INTO knowledge_bases (name, description, department_code)
                VALUES ('默认企业知识库', '系统初始化默认知识库', 'default')
                ON CONFLICT (name) DO NOTHING
                """
            )
            conn.commit()

        logger.info("Database schema initialized. BM25 backend = %s", self.bm25_backend)
        return {"status": "ok", "bm25_backend": self.bm25_backend}

    def _setup_paradedb_bm25(self, conn: Any) -> str:
        """依次尝试新版/旧版 ParadeDB pg_search 语法，均不可用时优雅回退至 Python jieba BM25。"""
        try:
            conn.execute("CREATE EXTENSION IF NOT EXISTS pg_search;")
            conn.commit()
        except Exception as exc:
            conn.rollback()
            logger.warning("pg_search extension unavailable (%s); using python_jieba BM25 fallback.", exc)
            return "python_jieba"

        # 语法 A：ParadeDB 新版（USING bm25 / paradedb + pdb.jieba）
        for index_method in ("paradedb", "bm25"):
            try:
                conn.execute(
                    f"""
                    CREATE INDEX IF NOT EXISTS idx_child_chunks_bm25
                    ON child_chunks
                    USING {index_method} (id, kb_id, (search_text::pdb.jieba))
                    WITH (key_field = 'id');
                    """
                )
                conn.commit()
                return "paradedb_modern"
            except Exception as exc:
                conn.rollback()
                logger.debug("ParadeDB modern syntax (%s) failed: %s", index_method, exc)

        # 语法 B：无 WITH key_field 的新版写法（ParadeDB 0.21+）
        try:
            conn.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_child_chunks_bm25
                ON child_chunks
                USING paradedb (id, kb_id, (search_text::pdb.jieba));
                """
            )
            conn.commit()
            return "paradedb_modern"
        except Exception as exc:
            conn.rollback()
            logger.debug("ParadeDB 0.21+ syntax failed: %s", exc)

        # 语法 C：ParadeDB 较早期 text_fields JSON 写法
        try:
            conn.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_child_chunks_bm25
                ON child_chunks
                USING bm25 (id, kb_id, search_text)
                WITH (
                    key_field = 'id',
                    text_fields = '{"search_text": {"tokenizer": {"type": "chinese_compatible"}}}'
                );
                """
            )
            conn.commit()
            return "paradedb_legacy"
        except Exception as exc:
            conn.rollback()
            logger.warning("ParadeDB BM25 index setup failed (%s); falling back to python_jieba.", exc)
            return "python_jieba"

    # ------------------------------------------------------------------
    # Knowledge Base & Document CRUD
    # ------------------------------------------------------------------

    def list_knowledge_bases(self) -> list[dict[str, Any]]:
        sql = """
        SELECT
            kb.id, kb.name, kb.description, kb.department_code, kb.created_at,
            COUNT(DISTINCT d.id) AS doc_count,
            COUNT(DISTINCT c.id) AS chunk_count
        FROM knowledge_bases kb
        LEFT JOIN documents d ON d.kb_id = kb.id
        LEFT JOIN child_chunks c ON c.kb_id = kb.id
        GROUP BY kb.id
        ORDER BY kb.id ASC
        """
        with self.pool.connection() as conn:
            return list(conn.execute(sql).fetchall())

    def create_knowledge_base(
        self, name: str, description: str = "", department_code: str = "default"
    ) -> dict[str, Any]:
        sql = """
        INSERT INTO knowledge_bases (name, description, department_code)
        VALUES (%s, %s, %s)
        RETURNING id, name, description, department_code, created_at
        """
        with self.pool.connection() as conn:
            row = conn.execute(sql, (name, description, department_code)).fetchone()
            conn.commit()
            return dict(row)

    def knowledge_base_exists(self, kb_id: int) -> bool:
        with self.pool.connection() as conn:
            row = conn.execute("SELECT 1 FROM knowledge_bases WHERE id = %s LIMIT 1", (kb_id,)).fetchone()
            return row is not None

    def create_document(
        self,
        kb_id: int,
        filename: str,
        file_hash: str,
        parse_engine: str,
        chunk_strategy: str,
        storage_path: str = "",
        security_level: int = 1,
    ) -> dict[str, Any]:
        level = max(1, min(3, int(security_level)))
        sql = """
        INSERT INTO documents (
            kb_id, filename, file_hash, parse_engine, chunk_strategy, storage_path, security_level, status
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, 'processing')
        RETURNING id, kb_id, filename, file_hash, page_count, parse_engine, chunk_strategy,
                  security_level, storage_path, status, created_at
        """
        with self.pool.connection() as conn:
            row = conn.execute(
                sql, (kb_id, filename, file_hash, parse_engine, chunk_strategy, storage_path, level)
            ).fetchone()
            conn.commit()
            return dict(row)

    def update_document_status(
        self,
        doc_id: int,
        status: str,
        page_count: int | None = None,
        processed_pages: int | None = None,
        ocr_pages: int | None = None,
        parsed_markdown: str | None = None,
        error_message: str = "",
    ) -> None:
        sql = """
        UPDATE documents
        SET status = %s,
            page_count = COALESCE(%s, page_count),
            processed_pages = COALESCE(%s, processed_pages),
            ocr_pages = COALESCE(%s, ocr_pages),
            parsed_markdown = COALESCE(%s, parsed_markdown),
            error_message = %s
        WHERE id = %s
        """
        with self.pool.connection() as conn:
            conn.execute(
                sql,
                (status, page_count, processed_pages, ocr_pages, parsed_markdown, error_message, doc_id),
            )
            conn.commit()

    def get_document_status(self, doc_id: int) -> dict[str, Any] | None:
        sql = """
        SELECT d.id, d.kb_id, d.filename, d.page_count, d.processed_pages, d.ocr_pages,
               d.parse_engine, d.chunk_strategy, d.security_level, d.status, d.error_message, d.created_at,
               COUNT(c.id) AS chunk_count
        FROM documents d
        LEFT JOIN child_chunks c ON c.doc_id = d.id
        WHERE d.id = %s
        GROUP BY d.id
        """
        with self.pool.connection() as conn:
            row = conn.execute(sql, (doc_id,)).fetchone()
            return dict(row) if row else None

    def list_documents(self, kb_id: int | None = None) -> list[dict[str, Any]]:
        sql = """
        SELECT
            d.id, d.kb_id, d.filename, d.file_hash, d.page_count,
            d.processed_pages, d.ocr_pages,
            d.parse_engine, d.chunk_strategy, d.security_level, d.status, d.error_message, d.created_at,
            COUNT(c.id) AS chunk_count
        FROM documents d
        LEFT JOIN child_chunks c ON c.doc_id = d.id
        WHERE (%s::BIGINT IS NULL OR d.kb_id = %s)
        GROUP BY d.id
        ORDER BY d.id DESC
        """
        with self.pool.connection() as conn:
            return list(conn.execute(sql, (kb_id, kb_id)).fetchall())

    def delete_document_with_path(self, doc_id: int) -> tuple[bool, str]:
        with self.pool.connection() as conn:
            row = conn.execute(
                "DELETE FROM documents WHERE id = %s RETURNING kb_id, storage_path",
                (doc_id,),
            ).fetchone()
            conn.commit()
            deleted = row is not None
        if deleted and row is not None:
            self._invalidate_bm25_cache()
            self.invalidate_semantic_cache(int(row["kb_id"]))
            return True, str(row.get("storage_path") or "")
        return False, ""

    def delete_document(self, doc_id: int) -> bool:
        deleted, _ = self.delete_document_with_path(doc_id)
        return deleted

    def find_document_by_hash(self, kb_id: int, file_hash: str) -> dict[str, Any] | None:
        sql = """
        SELECT id, kb_id, filename, file_hash, page_count, status, created_at
        FROM documents
        WHERE kb_id = %s AND file_hash = %s AND status = 'completed'
        ORDER BY id DESC
        LIMIT 1
        """
        with self.pool.connection() as conn:
            row = conn.execute(sql, (kb_id, file_hash)).fetchone()
            return dict(row) if row else None

    def find_document_by_filename(self, kb_id: int, filename: str) -> dict[str, Any] | None:
        sql = """
        SELECT id, kb_id, filename, file_hash, page_count, parsed_markdown, status, created_at
        FROM documents
        WHERE kb_id = %s AND filename = %s
        ORDER BY id DESC
        LIMIT 1
        """
        with self.pool.connection() as conn:
            row = conn.execute(sql, (kb_id, filename)).fetchone()
            return dict(row) if row else None

    def append_faq_chunk(
        self,
        *,
        kb_id: int,
        doc_filename: str,
        heading_path: str,
        parent_content: str,
        child_content: str,
        search_text: str,
        embedding: list[float],
    ) -> dict[str, Any]:
        """将人工审核/AI辅助起草的纠偏 FAQ 直接写入指定知识库并同步建向量与 BM25 索引。"""
        with self.pool.connection() as conn:
            doc = conn.execute(
                """
                SELECT id, page_count, parsed_markdown
                FROM documents
                WHERE kb_id = %s AND filename = %s AND parse_engine = 'faq_feedback'
                ORDER BY id DESC LIMIT 1
                """,
                (kb_id, doc_filename),
            ).fetchone()

            if doc is None:
                doc = conn.execute(
                    """
                    INSERT INTO documents (
                        kb_id, filename, file_hash, page_count, processed_pages, ocr_pages,
                        parse_engine, chunk_strategy, parsed_markdown, status
                    )
                    VALUES (%s, %s, 'faq_curated', 1, 1, 0, 'faq_feedback', 'faq', '', 'completed')
                    RETURNING id, page_count, parsed_markdown
                    """,
                    (kb_id, doc_filename),
                ).fetchone()

            doc_id = int(doc["id"])
            next_idx_row = conn.execute(
                "SELECT COALESCE(MAX(chunk_index), -1) + 1 AS next_idx FROM parent_chunks WHERE doc_id = %s",
                (doc_id,),
            ).fetchone()
            next_p_idx = int(next_idx_row["next_idx"])
            page_no = next_p_idx + 1

            p_row = conn.execute(
                """
                INSERT INTO parent_chunks (doc_id, kb_id, chunk_index, heading_path, page_start, page_end, content)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                RETURNING id
                """,
                (doc_id, kb_id, next_p_idx, heading_path, page_no, page_no, parent_content),
            ).fetchone()
            parent_id = int(p_row["id"])

            c_row = conn.execute(
                """
                INSERT INTO child_chunks (
                    parent_id, doc_id, kb_id, chunk_index, page_no, heading_path,
                    content, contextual_prefix, search_text, embedding
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, '', %s, %s)
                RETURNING id
                """,
                (parent_id, doc_id, kb_id, next_p_idx, page_no, heading_path, child_content, search_text, embedding),
            ).fetchone()
            child_id = int(c_row["id"])

            existing_md = (doc["parsed_markdown"] or "").strip()
            new_block = f"<!-- Page {page_no} -->\n## {heading_path}\n{parent_content}"
            updated_md = f"{existing_md}\n\n{new_block}".strip() if existing_md else new_block
            conn.execute(
                """
                UPDATE documents
                SET page_count = %s, processed_pages = %s, parsed_markdown = %s, status = 'completed'
                WHERE id = %s
                """,
                (page_no, page_no, updated_md, doc_id),
            )
            conn.commit()
            res_payload = {"doc_id": doc_id, "parent_id": parent_id, "child_id": child_id, "page_no": page_no}
        self._invalidate_bm25_cache()
        self.invalidate_semantic_cache(kb_id)
        return res_payload

    def get_document_chunks(self, doc_id: int) -> dict[str, Any] | None:
        with self.pool.connection() as conn:
            doc = conn.execute(
                """
                SELECT id, kb_id, filename, page_count, parse_engine, chunk_strategy,
                       parsed_markdown, status, created_at
                FROM documents WHERE id = %s
                """,
                (doc_id,),
            ).fetchone()
            if not doc:
                return None
            chunks = conn.execute(
                """
                SELECT c.id, c.parent_id, c.chunk_index, c.page_no, c.heading_path,
                       c.content, c.contextual_prefix, p.content AS parent_content
                FROM child_chunks c
                JOIN parent_chunks p ON p.id = c.parent_id
                WHERE c.doc_id = %s
                ORDER BY c.chunk_index ASC
                """,
                (doc_id,),
            ).fetchall()
            return {"document": dict(doc), "chunks": [dict(r) for r in chunks]}

    def insert_chunks_batch(
        self,
        doc_id: int,
        kb_id: int,
        parents: list[dict[str, Any]],
        children: list[dict[str, Any]],
    ) -> tuple[int, int]:
        """事务性批量写入父块与子块及其向量（采用 psycopg3 pipeline executemany 批量提交）。"""
        with self.pool.connection() as conn:
            parent_id_map: dict[int, int] = {}
            if parents:
                parent_params = [
                    (
                        doc_id,
                        kb_id,
                        idx,
                        p.get("heading_path", ""),
                        p.get("page_start", 1),
                        p.get("page_end", 1),
                        p["content"],
                    )
                    for idx, p in enumerate(parents)
                ]
                with conn.cursor() as cur:
                    cur.executemany(
                        """
                        INSERT INTO parent_chunks (doc_id, kb_id, chunk_index, heading_path, page_start, page_end, content)
                        VALUES (%s, %s, %s, %s, %s, %s, %s)
                        RETURNING id
                        """,
                        parent_params,
                        returning=True,
                    )
                    idx = 0
                    while True:
                        row = cur.fetchone()
                        if row is not None:
                            parent_id_map[idx] = int(row["id"])
                            idx += 1
                        if not cur.nextset():
                            break

            if children:
                child_params = [
                    (
                        parent_id_map[c["parent_idx"]],
                        doc_id,
                        kb_id,
                        idx,
                        c.get("page_no", 1),
                        c.get("heading_path", ""),
                        c["content"],
                        c.get("contextual_prefix", ""),
                        c["search_text"],
                        c["embedding"],
                    )
                    for idx, c in enumerate(children)
                ]
                with conn.cursor() as cur:
                    cur.executemany(
                        """
                        INSERT INTO child_chunks (
                            parent_id, doc_id, kb_id, chunk_index, page_no, heading_path,
                            content, contextual_prefix, search_text, embedding
                        )
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                        """,
                        child_params,
                    )
            conn.commit()
        self._invalidate_bm25_cache()
        self.invalidate_semantic_cache(kb_id)
        return len(parents), len(children)

    # ------------------------------------------------------------------
    # Retrieval Queries (Dense / BM25)
    # ------------------------------------------------------------------

    def search_dense(
        self,
        query_embedding: list[float],
        kb_ids: list[int] | None,
        top_k: int = 20,
        max_security_level: int | None = None,
        allowed_departments: list[str] | None = None,
    ) -> list[CandidateChunk]:
        """稠密向量检索（pgvector HNSW 余弦相似度 + 知识库/部门/文档密级三重前置硬过滤）。"""
        if kb_ids is not None and len(kb_ids) == 0:
            return []
        enforce_depts = allowed_departments is not None and "*" not in allowed_departments
        if enforce_depts and not allowed_departments:
            return []
        filter_clause = "WHERE c.embedding IS NOT NULL"
        params: dict[str, Any] = {
            "query_vec": query_embedding,
            "top_k": top_k,
        }
        if kb_ids is not None:
            filter_clause += " AND c.kb_id = ANY(%(kb_ids)s)"
            params["kb_ids"] = kb_ids
        if max_security_level is not None:
            filter_clause += " AND d.security_level <= %(max_security_level)s"
            params["max_security_level"] = int(max_security_level)
        kb_join = ""
        if enforce_depts:
            kb_join = "JOIN knowledge_bases kb ON kb.id = c.kb_id"
            filter_clause += " AND kb.department_code = ANY(%(allowed_departments)s)"
            params["allowed_departments"] = list(allowed_departments or [])

        sql = f"""
        SELECT
            c.id AS chunk_id, c.parent_id, c.doc_id, c.kb_id,
            d.filename, c.page_no, c.heading_path,
            c.content, c.contextual_prefix,
            p.content AS parent_content,
            1 - (c.embedding <=> %(query_vec)s::vector) AS dense_score
        FROM child_chunks c
        JOIN parent_chunks p ON p.id = c.parent_id
        JOIN documents d ON d.id = c.doc_id
        {kb_join}
        {filter_clause}
        ORDER BY c.embedding <=> %(query_vec)s::vector ASC
        LIMIT %(top_k)s
        """
        with self.pool.connection() as conn:
            rows = conn.execute(sql, params).fetchall()

        results: list[CandidateChunk] = []
        for rank, r in enumerate(rows, start=1):
            results.append(
                CandidateChunk(
                    chunk_id=r["chunk_id"],
                    parent_id=r["parent_id"],
                    doc_id=r["doc_id"],
                    kb_id=r["kb_id"],
                    filename=r["filename"],
                    page_no=r["page_no"],
                    heading_path=r["heading_path"] or "",
                    content=r["content"],
                    contextual_prefix=r["contextual_prefix"] or "",
                    parent_content=r["parent_content"],
                    dense_rank=rank,
                    dense_score=float(r["dense_score"]),
                )
            )
        return results

    def search_bm25(
        self,
        query: str,
        kb_ids: list[int] | None,
        top_k: int = 20,
        max_security_level: int | None = None,
        allowed_departments: list[str] | None = None,
    ) -> list[CandidateChunk]:
        """中文 BM25 稀疏检索：优先走 ParadeDB pg_search，失败则无缝回退 Python jieba + rank-bm25。"""
        if kb_ids is not None and len(kb_ids) == 0:
            return []
        if allowed_departments is not None and "*" not in allowed_departments and not allowed_departments:
            return []
        if self.bm25_backend in {"paradedb_modern", "paradedb_legacy"}:
            try:
                return self._search_bm25_paradedb(
                    query=query,
                    kb_ids=kb_ids,
                    top_k=top_k,
                    max_security_level=max_security_level,
                    allowed_departments=allowed_departments,
                )
            except Exception as exc:
                logger.warning("ParadeDB BM25 query failed (%s); falling back to python_jieba.", exc)
        return self._search_bm25_python(
            query=query,
            kb_ids=kb_ids,
            top_k=top_k,
            max_security_level=max_security_level,
            allowed_departments=allowed_departments,
        )

    def _search_bm25_paradedb(
        self,
        query: str,
        kb_ids: list[int] | None,
        top_k: int,
        max_security_level: int | None = None,
        allowed_departments: list[str] | None = None,
    ) -> list[CandidateChunk]:
        cleaned = query.strip()
        if not cleaned:
            return []

        enforce_depts = allowed_departments is not None and "*" not in allowed_departments
        params: list[Any] = [cleaned]
        extra_clauses: list[str] = []
        if kb_ids is not None:
            extra_clauses.append("AND c.kb_id = ANY(%s)")
            params.append(kb_ids)
        if max_security_level is not None:
            extra_clauses.append("AND d.security_level <= %s")
            params.append(int(max_security_level))
        kb_join = ""
        if enforce_depts:
            kb_join = "JOIN knowledge_bases kb ON kb.id = c.kb_id"
            extra_clauses.append("AND kb.department_code = ANY(%s)")
            params.append(list(allowed_departments or []))
        params.append(top_k)

        # ParadeDB @@@ 操作符配合 paradedb.score(c.id)
        sql = f"""
        SELECT
            c.id AS chunk_id, c.parent_id, c.doc_id, c.kb_id,
            d.filename, c.page_no, c.heading_path,
            c.content, c.contextual_prefix,
            p.content AS parent_content,
            paradedb.score(c.id) AS bm25_score
        FROM child_chunks c
        JOIN parent_chunks p ON p.id = c.parent_id
        JOIN documents d ON d.id = c.doc_id
        {kb_join}
        WHERE c.search_text @@@ %s
          {" ".join(extra_clauses)}
        ORDER BY bm25_score DESC
        LIMIT %s
        """
        with self.pool.connection() as conn:
            rows = conn.execute(sql, tuple(params)).fetchall()

        results: list[CandidateChunk] = []
        for rank, r in enumerate(rows, start=1):
            results.append(
                CandidateChunk(
                    chunk_id=r["chunk_id"],
                    parent_id=r["parent_id"],
                    doc_id=r["doc_id"],
                    kb_id=r["kb_id"],
                    filename=r["filename"],
                    page_no=r["page_no"],
                    heading_path=r["heading_path"] or "",
                    content=r["content"],
                    contextual_prefix=r["contextual_prefix"] or "",
                    parent_content=r["parent_content"],
                    bm25_rank=rank,
                    bm25_score=float(r["bm25_score"]),
                )
            )
        return results

    def _invalidate_bm25_cache(self) -> None:
        with self._bm25_lock:
            self._bm25_cache.clear()

    def _get_or_build_python_bm25(
        self,
        kb_ids: list[int] | None,
        max_security_level: int | None = None,
        allowed_departments: list[str] | None = None,
    ) -> tuple[list[dict[str, Any]], BM25Okapi] | None:
        enforce_depts = allowed_departments is not None and "*" not in allowed_departments
        dept_suffix = f":dept={','.join(sorted(set(allowed_departments or [])))}" if enforce_depts else ""
        base_key = self._kb_ids_cache_key(kb_ids, max_security_level=max_security_level)
        if base_key is None:
            return None
        cache_key = f"{base_key}{dept_suffix}"
        with self._bm25_lock:
            cached = self._bm25_cache.get(cache_key)
            if cached is not None:
                return cached

        params: list[Any] = []
        conditions: list[str] = []
        if kb_ids is not None:
            conditions.append("c.kb_id = ANY(%s)")
            params.append(kb_ids)
        if max_security_level is not None:
            conditions.append("d.security_level <= %s")
            params.append(int(max_security_level))
        kb_join = ""
        if enforce_depts:
            kb_join = "JOIN knowledge_bases kb ON kb.id = c.kb_id"
            conditions.append("kb.department_code = ANY(%s)")
            params.append(list(allowed_departments or []))
        where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""

        sql = f"""
        SELECT
            c.id AS chunk_id, c.parent_id, c.doc_id, c.kb_id,
            d.filename, c.page_no, c.heading_path,
            c.content, c.contextual_prefix, c.search_text
        FROM child_chunks c
        JOIN documents d ON d.id = c.doc_id
        {kb_join}
        {where_clause}
        """
        with self.pool.connection() as conn:
            rows = [dict(r) for r in conn.execute(sql, tuple(params)).fetchall()]

        if not rows:
            return None

        tokenized_corpus = [
            [t.strip() for t in jieba.cut_for_search(r["search_text"]) if t.strip()]
            for r in rows
        ]
        bm25 = BM25Okapi(tokenized_corpus)
        with self._bm25_lock:
            if len(self._bm25_cache) >= 32:
                self._bm25_cache.clear()
            self._bm25_cache[cache_key] = (rows, bm25)
        return rows, bm25

    def _search_bm25_python(
        self,
        query: str,
        kb_ids: list[int] | None,
        top_k: int,
        max_security_level: int | None = None,
        allowed_departments: list[str] | None = None,
    ) -> list[CandidateChunk]:
        """应用层兜底中文 BM25（带内存分词索引缓存 + 按需懒加载父块正文）。"""
        query_tokens = [t.strip() for t in jieba.cut_for_search(query) if t.strip()]
        if not query_tokens:
            return []

        built = self._get_or_build_python_bm25(
            kb_ids,
            max_security_level=max_security_level,
            allowed_departments=allowed_departments,
        )
        if built is None:
            return []
        rows, bm25 = built
        scores = bm25.get_scores(query_tokens)

        scored_pairs = sorted(
            ((float(score), row) for score, row in zip(scores, rows, strict=True) if score > 0),
            key=lambda x: x[0],
            reverse=True,
        )[:top_k]

        if not scored_pairs:
            return []

        parent_ids = list({int(row["parent_id"]) for _, row in scored_pairs})
        parent_map: dict[int, str] = {}
        with self.pool.connection() as conn:
            p_rows = conn.execute(
                "SELECT id, content FROM parent_chunks WHERE id = ANY(%s)",
                (parent_ids,),
            ).fetchall()
            for pr in p_rows:
                parent_map[int(pr["id"])] = pr["content"]

        results: list[CandidateChunk] = []
        for rank, (score, r) in enumerate(scored_pairs, start=1):
            results.append(
                CandidateChunk(
                    chunk_id=r["chunk_id"],
                    parent_id=r["parent_id"],
                    doc_id=r["doc_id"],
                    kb_id=r["kb_id"],
                    filename=r["filename"],
                    page_no=r["page_no"],
                    heading_path=r["heading_path"] or "",
                    content=r["content"],
                    contextual_prefix=r["contextual_prefix"] or "",
                    parent_content=parent_map.get(int(r["parent_id"]), r["content"]),
                    bm25_rank=rank,
                    bm25_score=score,
                )
            )
        return results

    # ------------------------------------------------------------------
    # QA Audit Logs
    # ------------------------------------------------------------------

    def save_qa_log(
        self,
        *,
        user_id: str,
        kb_ids: list[int],
        question: str,
        answer: str,
        retrieval_mode: str,
        use_rerank: bool,
        is_refused: bool,
        top_score: float | None,
        citations: list[dict[str, Any]],
        metrics: dict[str, Any],
        latency_ms: int,
        trace_id: str = "",
    ) -> int:
        sql = """
        INSERT INTO qa_logs (
            user_id, kb_ids, question, answer, retrieval_mode, use_rerank,
            is_refused, top_score, citations_json, metrics_json, latency_ms, trace_id
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb, %s::jsonb, %s, %s)
        RETURNING id
        """
        with self.pool.connection() as conn:
            row = conn.execute(
                sql,
                (
                    user_id,
                    kb_ids,
                    question,
                    answer,
                    retrieval_mode,
                    use_rerank,
                    is_refused,
                    top_score,
                    json.dumps(citations, ensure_ascii=False),
                    json.dumps(metrics, ensure_ascii=False),
                    latency_ms,
                    trace_id,
                ),
            ).fetchone()
            conn.commit()
            return int(row["id"])

    def list_qa_logs(self, limit: int = 50) -> list[dict[str, Any]]:
        sql = """
        SELECT id, user_id, kb_ids, question, answer, retrieval_mode, use_rerank,
               is_refused, top_score, citations_json, metrics_json, latency_ms, trace_id,
               feedback, feedback_note, resolved_status, created_at
        FROM qa_logs
        ORDER BY id DESC
        LIMIT %s
        """
        with self.pool.connection() as conn:
            return list(conn.execute(sql, (limit,)).fetchall())

    def update_qa_feedback(self, log_id: int, rating: int, note: str = "") -> bool:
        sql = """
        UPDATE qa_logs
        SET feedback = %s,
            feedback_note = CASE WHEN %s <> '' THEN %s ELSE feedback_note END
        WHERE id = %s
        """
        with self.pool.connection() as conn:
            cur = conn.execute(sql, (rating, note, note, log_id))
            conn.commit()
            return cur.rowcount > 0

    def mark_qa_resolved(self, log_ids: list[int], status: str = "faq_added") -> int:
        if not log_ids:
            return 0
        sql = "UPDATE qa_logs SET resolved_status = %s WHERE id = ANY(%s)"
        with self.pool.connection() as conn:
            cur = conn.execute(sql, (status, log_ids))
            conn.commit()
            return cur.rowcount

    def get_corpus_diagnostics(self) -> dict[str, Any]:
        """统计语料入库健康度：零切片文档、无章节标题文档与重复哈希文档，供自动优化建议生成。"""
        sql_docs = """
        SELECT
            d.id, d.kb_id, kb.name AS kb_name, d.filename, d.file_hash,
            d.parse_engine, d.chunk_strategy, d.status,
            COUNT(c.id) AS chunk_count,
            SUM(CASE WHEN COALESCE(c.heading_path, '') = '' THEN 1 ELSE 0 END) AS no_heading_chunks
        FROM documents d
        JOIN knowledge_bases kb ON kb.id = d.kb_id
        LEFT JOIN child_chunks c ON c.doc_id = d.id
        GROUP BY d.id, kb.name
        ORDER BY d.id DESC
        """
        with self.pool.connection() as conn:
            docs = [dict(r) for r in conn.execute(sql_docs).fetchall()]
        return {"documents": docs}

    # ------------------------------------------------------------------
    # Semantic Cache (pgvector + 严格权限隔离)
    # ------------------------------------------------------------------

    @staticmethod
    def _kb_ids_cache_key(
        kb_ids: list[int] | None,
        max_security_level: int | None = None,
    ) -> str | None:
        if kb_ids is None:
            base = "__all__"
        elif not kb_ids:
            return None
        else:
            base = ",".join(str(i) for i in sorted(set(kb_ids)))
        if max_security_level is not None:
            return f"{base}:sec{int(max_security_level)}"
        return base

    def has_semantic_cache_entries(
        self,
        kb_ids: list[int] | None,
        max_security_level: int | None = None,
    ) -> bool:
        kb_key = self._kb_ids_cache_key(kb_ids, max_security_level=max_security_level)
        if kb_key is None:
            return False
        with self.pool.connection() as conn:
            row = conn.execute(
                "SELECT 1 FROM semantic_cache WHERE kb_ids_key = %s LIMIT 1",
                (kb_key,),
            ).fetchone()
            return row is not None

    def lookup_semantic_cache(
        self,
        *,
        kb_ids: list[int] | None,
        query_vec: list[float],
        min_similarity: float = 0.96,
        max_security_level: int | None = None,
    ) -> dict[str, Any] | None:
        kb_key = self._kb_ids_cache_key(kb_ids, max_security_level=max_security_level)
        if kb_key is None:
            return None
        sql = """
        SELECT id, question, answer, citations_json, top_score, model,
               1 - (question_vec <=> %(qvec)s::vector) AS similarity
        FROM semantic_cache
        WHERE kb_ids_key = %(kb_key)s
        ORDER BY question_vec <=> %(qvec)s::vector ASC
        LIMIT 1
        """
        with self.pool.connection() as conn:
            row = conn.execute(sql, {"qvec": query_vec, "kb_key": kb_key}).fetchone()
            if not row:
                return None
            sim = float(row["similarity"])
            if sim < min_similarity:
                return None
            conn.execute(
                "UPDATE semantic_cache SET hit_count = hit_count + 1, last_hit_at = NOW() WHERE id = %s",
                (row["id"],),
            )
            conn.commit()
            return {
                "cache_id": int(row["id"]),
                "matched_question": row["question"],
                "answer": row["answer"],
                "citations": list(row["citations_json"] or []),
                "top_score": row["top_score"],
                "model": row["model"] or "",
                "similarity": round(sim, 4),
            }

    def save_semantic_cache(
        self,
        *,
        kb_ids: list[int] | None,
        question: str,
        query_vec: list[float],
        answer: str,
        citations: list[dict[str, Any]],
        top_score: float | None,
        model: str,
        max_entries: int = 2000,
        ttl_days: int = 30,
        max_security_level: int | None = None,
    ) -> None:
        kb_key = self._kb_ids_cache_key(kb_ids, max_security_level=max_security_level)
        if kb_key is None or not answer.strip():
            return
        with self.pool.connection() as conn:
            # 防止同语义问题无限追加重复缓存条目
            existing = conn.execute(
                """
                SELECT id FROM semantic_cache
                WHERE kb_ids_key = %s AND 1 - (question_vec <=> %s::vector) >= 0.97
                LIMIT 1
                """,
                (kb_key, query_vec),
            ).fetchone()
            if existing is not None:
                conn.execute(
                    """
                    UPDATE semantic_cache
                    SET answer = %s, citations_json = %s::jsonb, top_score = %s, model = %s, last_hit_at = NOW()
                    WHERE id = %s
                    """,
                    (answer, json.dumps(citations, ensure_ascii=False), top_score, model, existing["id"]),
                )
            else:
                conn.execute(
                    """
                    INSERT INTO semantic_cache (kb_ids_key, question, question_vec, answer, citations_json, top_score, model)
                    VALUES (%s, %s, %s, %s, %s::jsonb, %s, %s)
                    """,
                    (kb_key, question, query_vec, answer, json.dumps(citations, ensure_ascii=False), top_score, model),
                )
                if ttl_days > 0:
                    conn.execute(
                        "DELETE FROM semantic_cache WHERE last_hit_at < NOW() - (%s * INTERVAL '1 day')",
                        (ttl_days,),
                    )
                if max_entries > 0:
                    conn.execute(
                        """
                        DELETE FROM semantic_cache
                        WHERE id IN (
                            SELECT id FROM semantic_cache
                            ORDER BY last_hit_at DESC
                            OFFSET %s
                        )
                        """,
                        (max_entries,),
                    )
            conn.commit()

    def invalidate_semantic_cache(self, kb_id: int | None = None) -> int:
        with self.pool.connection() as conn:
            if kb_id is None:
                cur = conn.execute("DELETE FROM semantic_cache")
            else:
                cur = conn.execute(
                    """
                    DELETE FROM semantic_cache
                    WHERE split_part(kb_ids_key, ':', 1) = '__all__'
                       OR (%s::TEXT) = ANY(string_to_array(split_part(kb_ids_key, ':', 1), ','))
                    """,
                    (kb_id,),
                )
            conn.commit()
            return cur.rowcount

    def get_semantic_cache_stats(self) -> dict[str, int]:
        sql = "SELECT COUNT(*) AS entries, COALESCE(SUM(hit_count), 0) AS total_hits FROM semantic_cache"
        with self.pool.connection() as conn:
            row = conn.execute(sql).fetchone()
        return {"entries": int(row["entries"]), "total_hits": int(row["total_hits"])}
