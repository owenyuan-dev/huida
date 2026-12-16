"""QA 审计、反馈与语料诊断。"""

from __future__ import annotations

import json
from typing import Any


class AnalyticsMixin:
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
