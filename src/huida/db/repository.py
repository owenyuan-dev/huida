"""ParadeDB / PostgreSQL 数据访问层门面（组合各职责 mixin，对外 API 保持不变）。"""

from __future__ import annotations

from huida.db.repository_analytics import AnalyticsMixin
from huida.db.repository_base import BaseRepository
from huida.db.repository_common import SCHEMA_SQL_PATH, CandidateChunk
from huida.db.repository_contact import ContactMixin
from huida.db.repository_documents import DocumentsMixin
from huida.db.repository_retrieval import RetrievalMixin

__all__ = ["DatabaseRepository", "CandidateChunk", "SCHEMA_SQL_PATH"]


class DatabaseRepository(DocumentsMixin, RetrievalMixin, AnalyticsMixin, ContactMixin, BaseRepository):
    """单库一体化仓储：文档 CRUD、双路检索、语义缓存与审计日志的组合门面。"""
