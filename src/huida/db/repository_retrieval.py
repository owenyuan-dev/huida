"""稠密 / BM25 召回与语义缓存。"""

from __future__ import annotations

import json
from typing import Any

import jieba
from rank_bm25 import BM25Okapi

from huida.db.repository_common import CandidateChunk, logger


class RetrievalMixin:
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
            d.filename, d.source_url, c.page_no, c.heading_path,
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
                    source_url=r["source_url"] or "",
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
            d.filename, d.source_url, c.page_no, c.heading_path,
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
                    source_url=r["source_url"] or "",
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
            d.filename, d.source_url, c.page_no, c.heading_path,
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
                    source_url=r.get("source_url") or "",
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

    def has_semantic_cache_entries(
        self,
        kb_ids: list[int] | None,
        max_security_level: int | None = None,
        allowed_departments: list[str] | None = None,
    ) -> bool:
        kb_key = self._kb_ids_cache_key(
            kb_ids,
            max_security_level=max_security_level,
            allowed_departments=allowed_departments,
        )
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
        allowed_departments: list[str] | None = None,
    ) -> dict[str, Any] | None:
        kb_key = self._kb_ids_cache_key(
            kb_ids,
            max_security_level=max_security_level,
            allowed_departments=allowed_departments,
        )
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
        allowed_departments: list[str] | None = None,
    ) -> None:
        kb_key = self._kb_ids_cache_key(
            kb_ids,
            max_security_level=max_security_level,
            allowed_departments=allowed_departments,
        )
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
