"""知识库 / 文档 / 切片写入与查询。"""

from __future__ import annotations

from typing import Any

from pgvector.psycopg import register_vector

from huida.db.repository_common import SCHEMA_SQL_PATH, logger


class DocumentsMixin:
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
            conn.execute("ALTER TABLE documents ADD COLUMN IF NOT EXISTS source_url TEXT DEFAULT '';")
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
        source_url: str = "",
    ) -> dict[str, Any]:
        level = max(1, min(3, int(security_level)))
        sql = """
        INSERT INTO documents (
            kb_id, filename, file_hash, parse_engine, chunk_strategy, storage_path, security_level,
            source_url, status
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, 'processing')
        RETURNING id, kb_id, filename, file_hash, page_count, parse_engine, chunk_strategy,
                  security_level, storage_path, source_url, status, created_at
        """
        with self.pool.connection() as conn:
            row = conn.execute(
                sql,
                (kb_id, filename, file_hash, parse_engine, chunk_strategy, storage_path, level, source_url),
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

    def get_document_for_retry(self, doc_id: int) -> dict[str, Any] | None:
        sql = """
        SELECT id, kb_id, filename, storage_path, parse_engine, chunk_strategy, status
        FROM documents
        WHERE id = %s
        """
        with self.pool.connection() as conn:
            row = conn.execute(sql, (doc_id,)).fetchone()
            return dict(row) if row else None

    def fail_inflight_documents(self, *, reason: str = "服务重启导致解析中断，请重试") -> int:
        """启动自愈：进程重启后所有 processing/indexing 文档的工作线程已丢失，统一标记失败。"""
        sql = """
        UPDATE documents
        SET status = 'failed', error_message = %s
        WHERE status IN ('processing', 'indexing')
        """
        with self.pool.connection() as conn:
            cursor = conn.execute(sql, (reason,))
            conn.commit()
            return int(getattr(cursor, "rowcount", 0) or 0)

    def fail_stale_documents(self, *, stale_minutes: int = 60) -> int:
        """运行时兜底：解析状态长时间未推进时标记失败，允许管理员一键重试。"""
        sql = """
        UPDATE documents
        SET status = 'failed',
            error_message = '解析任务超过 %s 分钟未完成，已标记失败，请重试'
        WHERE status IN ('processing', 'indexing')
          AND created_at < NOW() - make_interval(mins => %s)
        """
        with self.pool.connection() as conn:
            cursor = conn.execute(sql, (stale_minutes, stale_minutes))
            conn.commit()
            return int(getattr(cursor, "rowcount", 0) or 0)

    def get_document_status(self, doc_id: int) -> dict[str, Any] | None:
        sql = """
        SELECT d.id, d.kb_id, d.filename, d.page_count, d.processed_pages, d.ocr_pages,
               d.parse_engine, d.chunk_strategy, d.security_level, d.source_url, d.status,
               d.error_message, d.created_at,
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
            d.parse_engine, d.chunk_strategy, d.security_level, d.source_url, d.status,
            d.error_message, d.created_at,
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
        SELECT id, kb_id, filename, file_hash, page_count, source_url, status, created_at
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
        SELECT id, kb_id, filename, file_hash, page_count, parsed_markdown, source_url, status, created_at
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
