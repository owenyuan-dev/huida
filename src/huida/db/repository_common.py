"""共享类型与常量：仓储 mixin 与检索层共用。"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path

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
    source_url: str = ""
    dense_rank: int | None = None
    dense_score: float | None = None
    bm25_rank: int | None = None
    bm25_score: float | None = None
    rrf_score: float | None = None
    rerank_score: float | None = None
