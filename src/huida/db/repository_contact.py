"""公网联系表单数据访问：落库、分页查询、AI 分诊结果与通知状态更新。"""

from __future__ import annotations

from typing import Any

from psycopg.types.json import Jsonb


class ContactMixin:
    def create_contact_request(
        self,
        *,
        name: str,
        contact: str,
        message: str,
        transcript: list[dict[str, str]],
        page_url: str = "",
        language: str = "zh",
        source: str = "widget",
        ip_hash: str = "",
        user_agent: str = "",
    ) -> dict[str, Any]:
        sql = """
        INSERT INTO contact_requests (
            name, contact, message, transcript_json, page_url, language, source, ip_hash, user_agent
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
        RETURNING id, name, contact, message, page_url, language, source, status, created_at
        """
        with self.pool.connection() as conn:
            row = conn.execute(
                sql,
                (
                    name,
                    contact,
                    message,
                    Jsonb(transcript),
                    page_url,
                    language,
                    source,
                    ip_hash,
                    user_agent,
                ),
            ).fetchone()
            conn.commit()
            return dict(row)

    def get_contact_request(self, request_id: int) -> dict[str, Any] | None:
        sql = """
        SELECT id, name, contact, message, transcript_json, page_url, language, source, status,
               ai_category, ai_urgency, ai_summary, ai_suggested_reply, ai_error, notified_at,
               created_at, updated_at
        FROM contact_requests
        WHERE id = %s
        """
        with self.pool.connection() as conn:
            row = conn.execute(sql, (request_id,)).fetchone()
            return dict(row) if row else None

    def list_contact_requests(
        self,
        *,
        status: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        sql = """
        SELECT id, name, contact, message, transcript_json, page_url, language, source, status,
               ai_category, ai_urgency, ai_summary, ai_suggested_reply, ai_error, notified_at,
               created_at, updated_at
        FROM contact_requests
        WHERE (%s::TEXT IS NULL OR status = %s)
        ORDER BY created_at DESC
        LIMIT %s OFFSET %s
        """
        with self.pool.connection() as conn:
            rows = conn.execute(sql, (status, status, limit, offset)).fetchall()
            return [dict(r) for r in rows]

    def save_contact_triage(
        self,
        *,
        request_id: int,
        category: str,
        urgency: str,
        summary: str,
        suggested_reply: str,
        error: str = "",
    ) -> dict[str, Any] | None:
        sql = """
        UPDATE contact_requests
        SET ai_category = %s,
            ai_urgency = %s,
            ai_summary = %s,
            ai_suggested_reply = %s,
            ai_error = %s,
            status = CASE WHEN status = 'new' THEN 'triaged' ELSE status END,
            updated_at = NOW()
        WHERE id = %s
        RETURNING id, status, ai_category, ai_urgency, ai_summary, ai_suggested_reply, ai_error
        """
        with self.pool.connection() as conn:
            row = conn.execute(
                sql,
                (category, urgency, summary, suggested_reply, error, request_id),
            ).fetchone()
            conn.commit()
            return dict(row) if row else None

    def mark_contact_notified(self, request_id: int) -> None:
        with self.pool.connection() as conn:
            conn.execute(
                "UPDATE contact_requests SET notified_at = NOW(), updated_at = NOW() WHERE id = %s",
                (request_id,),
            )
            conn.commit()

    def update_contact_status(self, request_id: int, status: str) -> dict[str, Any] | None:
        sql = """
        UPDATE contact_requests
        SET status = %s, updated_at = NOW()
        WHERE id = %s
        RETURNING id, status, updated_at
        """
        with self.pool.connection() as conn:
            row = conn.execute(sql, (status, request_id)).fetchone()
            conn.commit()
            return dict(row) if row else None
