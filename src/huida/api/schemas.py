"""FastAPI 请求与响应 Schema 定义（与前端 Naive UI Admin 及 Phase 2 Spring Boot 网关共享契约）。"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class KnowledgeBaseCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=128)
    description: str = Field(default="", max_length=1000)
    department_code: str = Field(default="default", max_length=64)


class ChatRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=2000)
    language: Literal["zh", "en", "auto"] = "auto"
    kb_ids: list[int] | None = Field(default=None, description="限定检索的知识库 ID 列表（供 RBAC 权限过滤）")
    retrieval_mode: Literal["dense", "bm25", "hybrid"] = "hybrid"
    use_rerank: bool = True
    use_parent_context: bool = True
    top_k: int = Field(default=20, ge=1, le=100)
    top_n: int = Field(default=5, ge=1, le=20)
    refusal_threshold: float | None = Field(default=None, ge=0.0, le=1.0)
    max_per_doc: int | None = Field(default=None, ge=1, le=10, description="单文档最多占用的 Top-N 槽位（跨文档多样性约束）")
    use_query_rewrite: bool = True
    use_semantic_cache: bool = True
    user_id: str = "anonymous"
    max_security_level: int | None = Field(
        default=None,
        ge=1,
        le=3,
        description="允许检索的最高文档密级（1=公开, 2=内部, 3=机密；经 Java 网关时由服务端 JWT 强制覆盖）",
    )


class DebugRetrieveRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=2000)
    kb_ids: list[int] | None = None
    retrieval_mode: Literal["dense", "bm25", "hybrid"] = "hybrid"
    use_rerank: bool = True
    top_k: int = Field(default=20, ge=1, le=100)
    top_n: int = Field(default=5, ge=1, le=20)
    refusal_threshold: float | None = Field(default=None, ge=0.0, le=1.0)
    max_per_doc: int | None = Field(default=None, ge=1, le=10)
    use_query_rewrite: bool = True
    max_security_level: int | None = Field(default=None, ge=1, le=3)


class SqlGuardProbeRequest(BaseModel):
    sql: str = Field(..., min_length=1, max_length=10000)
    allowed_departments: list[str] = Field(default_factory=lambda: ["public"])
    max_limit: int = Field(default=100, ge=1, le=500)


class QaFeedbackRequest(BaseModel):
    rating: Literal[-1, 0, 1]
    note: str = Field(default="", max_length=500)


class DraftFaqRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=2000)
    kb_ids: list[int] | None = None
    feedback_note: str = Field(default="", max_length=500)


class LearnFaqRequest(BaseModel):
    kb_id: int = Field(default=1, ge=1)
    question: str = Field(..., min_length=1, max_length=2000)
    standard_answer: str = Field(..., min_length=1, max_length=4000)
    log_ids: list[int] = Field(default_factory=list)


class IgnoreGapRequest(BaseModel):
    log_ids: list[int] = Field(default_factory=list)


class AgentStreamRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=2000)
    language: Literal["zh", "en", "auto"] = "auto"
    thread_id: str = Field(default="", max_length=128)
    kb_ids: list[int] | None = None
    allowed_departments: list[str] | None = None
    max_security_level: int | None = Field(default=None, ge=1, le=3)
    user_id: str = Field(default="anonymous", max_length=64)


class AgentResumeRequest(BaseModel):
    thread_id: str = Field(..., min_length=1, max_length=128)
    decision: Literal["approved", "rejected"]
    reviewer: str = Field(..., min_length=1, max_length=64)
    comment: str = Field(default="", max_length=500)
    approval_id: str | None = Field(default=None, max_length=64)


class ContactTranscriptItem(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(..., max_length=2000)


class ContactRequestIn(BaseModel):
    name: str = Field(..., min_length=1, max_length=80)
    contact: str = Field(..., min_length=3, max_length=120)
    message: str = Field(..., min_length=5, max_length=2000)
    transcript: list[ContactTranscriptItem] = Field(default_factory=list, max_length=20)
    page_url: str = Field(default="", max_length=500)
    language: Literal["zh", "en"] = "zh"
    source: Literal["widget", "site", "docs"] = "widget"
    consent: bool = False
    website: str = Field(default="", max_length=200)


class ContactStatusUpdate(BaseModel):
    status: Literal["new", "triaged", "in_progress", "replied", "closed"]
