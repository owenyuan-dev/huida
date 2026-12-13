"""FastAPI 主入口：提供知识库管理、文档上传解析、流式溯源问答、检索调试与健康检查接口。"""

from __future__ import annotations

import hashlib
import hmac
import json
import re
import uuid
from contextlib import asynccontextmanager
from dataclasses import asdict
from pathlib import Path
from typing import Annotated, Any, Literal

from fastapi import BackgroundTasks, FastAPI, File, Form, Header, HTTPException, Query, Request, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse

from huida.agent.biz_client import JavaBizClient
from huida.agent.nodes import AgentDependencies
from huida.agent.service import AgentService
from huida.analytics.optimizer import KnowledgeOptimizer
from huida.api.agent_router import build_agent_router
from huida.api.channels_router import build_channels_router
from huida.api.middleware import (
    RequestContextMiddleware,
    build_error_envelope,
    is_trusted_internal_request,
    resolve_max_security_level,
)
from huida.api.schemas import (
    ChatRequest,
    DebugRetrieveRequest,
    DraftFaqRequest,
    IgnoreGapRequest,
    KnowledgeBaseCreate,
    LearnFaqRequest,
    QaFeedbackRequest,
)
from huida.channels.base import CustomerServiceOrchestrator
from huida.config import get_settings
from huida.db.repository import DatabaseRepository
from huida.generation.chat import ChatService
from huida.ingestion.pipeline import IngestionPipeline
from huida.retrieval.engine import RetrievalEngine
from huida.text2sql.executor import ReadonlyPostgresRunner, Text2SQLExecutor


class _LlmSqlGeneratorAdapter:
    """将同步 LLMProvider 包装为异步 SqlGeneratorProtocol（经线程池调用，零阻塞事件循环）。"""

    def __init__(self, llm_provider: Any) -> None:
        self._llm = llm_provider

    async def generate_sql(self, messages: list[dict[str, str]]) -> str:
        return await run_in_threadpool(self._llm.chat, messages=messages)


class AppState:
    repo: DatabaseRepository
    ingestion: IngestionPipeline
    retrieval: RetrievalEngine
    chat: ChatService
    cs_orchestrator: CustomerServiceOrchestrator
    optimizer: KnowledgeOptimizer
    biz_client: JavaBizClient
    readonly_runner: ReadonlyPostgresRunner
    text2sql: Text2SQLExecutor
    agent: AgentService


state = AppState()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings = get_settings()
    Path(settings.upload_dir).mkdir(parents=True, exist_ok=True)

    repo = DatabaseRepository(settings.database_url)
    repo.open()
    repo.init_schema()

    state.repo = repo
    state.ingestion = IngestionPipeline(settings=settings, repo=repo)
    state.retrieval = RetrievalEngine(settings=settings, repo=repo)
    state.chat = ChatService(settings=settings, repo=repo, retrieval_engine=state.retrieval)
    state.cs_orchestrator = CustomerServiceOrchestrator(chat_service=state.chat)
    state.optimizer = KnowledgeOptimizer(
        settings=settings,
        repo=repo,
        retrieval_engine=state.retrieval,
        embedding_provider=state.retrieval.embedding_provider,
        llm_provider=state.chat.llm_provider,
    )
    state.biz_client = JavaBizClient(
        base_url=settings.java_biz_base_url,
        internal_token=settings.internal_api_token,
    )
    state.readonly_runner = ReadonlyPostgresRunner(settings.readonly_database_url)
    state.text2sql = Text2SQLExecutor(
        settings=settings,
        generator=_LlmSqlGeneratorAdapter(state.chat.llm_provider),
        runner=state.readonly_runner,
    )
    state.agent = AgentService(
        deps=AgentDependencies(
            retrieval_engine=state.retrieval,
            text2sql_executor=state.text2sql,
            biz_client=state.biz_client,
            max_context_chars=settings.max_context_chars,
        ),
        database_url=settings.database_url,
    )
    await state.agent.open()
    try:
        yield
    finally:
        for close_coro in (
            state.agent.close(),
            state.readonly_runner.close(),
            state.biz_client.aclose(),
        ):
            try:
                await close_coro
            except Exception:
                pass
        try:
            repo.close()
        except Exception:
            pass


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="Huida（慧答）· 企业知识库与 AI 副驾驶引擎",
        version="0.2.0",
        description="基于混合检索（ParadeDB pgvector + 中文 BM25 + RRF）与交叉编码器重排序的企业知识库问答后端",
        lifespan=lifespan,
    )

    origins = [o.strip() for o in settings.cors_origins.split(",") if o.strip()]
    allow_origins = origins or ["*"]
    app.add_middleware(
        CORSMiddleware,
        allow_origins=allow_origins,
        allow_credentials=("*" not in allow_origins),
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.add_middleware(RequestContextMiddleware)

    @app.exception_handler(Exception)
    async def _unhandled_exception_handler(_request: Request, exc: Exception):
        import logging

        logging.getLogger("huida.api").exception("Unhandled FastAPI error: %s", exc.__class__.__name__)
        return build_error_envelope(
            status_code=500,
            code="INTERNAL_ERROR",
            message="服务内部异常，请稍后重试",
        )

    def _verify_admin_key(
        x_admin_key: str | None,
        authorization: str | None = None,
    ) -> None:
        expected = get_settings().admin_api_key
        if not expected:
            return
        candidate = x_admin_key or ""
        if not candidate and authorization and authorization.startswith("Bearer "):
            candidate = authorization[7:].strip()
        if not candidate or not hmac.compare_digest(candidate, expected):
            raise HTTPException(status_code=401, detail="缺少或无效的管理员 API Key")

    def _verify_widget_key(
        x_widget_key: str | None,
        x_admin_key: str | None = None,
    ) -> None:
        s = get_settings()
        if s.admin_api_key and x_admin_key and hmac.compare_digest(x_admin_key, s.admin_api_key):
            return
        expected_key = s.widget_api_key
        if expected_key and (not x_widget_key or not hmac.compare_digest(x_widget_key, expected_key)):
            raise HTTPException(status_code=401, detail="无效的嵌入式 Widget API Key")

    def _sanitize_filename(raw_name: str) -> str:
        leaf = raw_name.replace("\\", "/").split("/")[-1]
        cleaned = re.sub(r"[\x00-\x1f<>:\"|?*]", "_", leaf).strip(" .")
        return cleaned or "document"

    async def _read_upload_bounded(file: UploadFile, max_bytes: int) -> bytes:
        chunks: list[bytes] = []
        total = 0
        while True:
            chunk = await file.read(1024 * 1024)
            if not chunk:
                break
            total += len(chunk)
            if total > max_bytes:
                raise HTTPException(
                    status_code=413,
                    detail=f"文件体积超过限制（最大允许 {max_bytes // (1024 * 1024)} MB）",
                )
            chunks.append(chunk)
        return b"".join(chunks)

    def _safe_unlink_upload(storage_path: str) -> None:
        if not storage_path:
            return
        try:
            upload_root = Path(get_settings().upload_dir).resolve()
            target = Path(storage_path).resolve()
            if target.is_relative_to(upload_root) and target.is_file():
                target.unlink(missing_ok=True)
        except Exception:
            pass

    @app.get("/api/v1/health")
    def health() -> dict[str, Any]:
        s = get_settings()
        _, _, llm_model = s.get_llm_config()
        _, _, emb_model = s.get_embedding_config()
        _, _, rerank_model, rerank_provider = s.get_rerank_config()
        _, _, ocr_model = s.get_ocr_config()
        return {
            "status": "ok",
            "bm25_backend": state.repo.bm25_backend,
            "agent_checkpointer": getattr(getattr(state, "agent", None), "checkpointer_backend", "uninitialized"),
            "providers": {
                "llm": {"resolved": s.resolve_provider(s.llm_provider, "llm"), "model": llm_model},
                "embedding": {
                    "resolved": s.resolve_provider(s.embedding_provider, "embedding"),
                    "model": emb_model,
                    "dimensions": s.embedding_dimensions,
                },
                "rerank": {"resolved": rerank_provider, "model": rerank_model},
                "ocr": {"resolved": s.resolve_provider(s.ocr_provider, "ocr"), "model": ocr_model},
            },
        }

    # ---------- 知识库管理 ----------
    @app.get("/api/v1/kbs")
    def list_kbs() -> dict[str, Any]:
        return {"items": state.repo.list_knowledge_bases()}

    @app.post("/api/v1/kbs")
    def create_kb(
        body: KnowledgeBaseCreate,
        x_admin_key: Annotated[str | None, Header()] = None,
        authorization: Annotated[str | None, Header()] = None,
    ) -> dict[str, Any]:
        _verify_admin_key(x_admin_key, authorization)
        try:
            item = state.repo.create_knowledge_base(
                name=body.name,
                description=body.description,
                department_code=body.department_code,
            )
            return {"item": item}
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"创建知识库失败: {exc}") from exc

    def _verify_admin_or_internal(
        x_admin_key: str | None = None,
        authorization: str | None = None,
        x_internal_token: str | None = None,
    ) -> None:
        s = get_settings()
        if is_trusted_internal_request(x_internal_token, s):
            return
        _verify_admin_key(x_admin_key, authorization)

    # ---------- 文档上传与切片管理 ----------
    @app.get("/api/v1/documents")
    def list_documents(
        kb_id: int | None = Query(default=None),
        x_admin_key: Annotated[str | None, Header()] = None,
        authorization: Annotated[str | None, Header()] = None,
        x_internal_token: Annotated[str | None, Header()] = None,
    ) -> dict[str, Any]:
        _verify_admin_or_internal(x_admin_key, authorization, x_internal_token)
        return {"items": state.repo.list_documents(kb_id=kb_id)}

    @app.post("/api/v1/documents/upload")
    async def upload_document(
        background_tasks: BackgroundTasks,
        file: Annotated[UploadFile, File(...)],
        kb_id: Annotated[int, Form()] = 1,
        parse_engine: Annotated[Literal["pymupdf", "vision_ocr", "smart_auto"], Form()] = "smart_auto",
        chunk_strategy: Annotated[Literal["recursive", "parent_child", "contextual"], Form()] = "parent_child",
        max_pages: Annotated[int | None, Form()] = None,
        async_mode: Annotated[bool, Form()] = False,
        dedup_strategy: Annotated[Literal["skip", "replace", "allow"], Form()] = "skip",
        security_level: Annotated[int, Form(ge=1, le=3)] = 1,
        x_admin_key: Annotated[str | None, Header()] = None,
        authorization: Annotated[str | None, Header()] = None,
    ) -> dict[str, Any]:
        _verify_admin_key(x_admin_key, authorization)
        if not file.filename:
            raise HTTPException(status_code=400, detail="文件名不能为空")

        clean_name = _sanitize_filename(file.filename)
        suffix = Path(clean_name).suffix.lower()
        if suffix not in {".pdf", ".docx", ".xlsx", ".md", ".txt"}:
            raise HTTPException(status_code=400, detail="当前仅支持 PDF / DOCX / XLSX / Markdown / TXT 文件")

        if not state.repo.knowledge_base_exists(kb_id):
            raise HTTPException(status_code=404, detail=f"目标知识库 #{kb_id} 不存在")

        max_bytes = max(1, get_settings().max_upload_size_mb) * 1024 * 1024
        content = await _read_upload_bounded(file, max_bytes=max_bytes)
        file_hash = hashlib.sha256(content).hexdigest()

        existing = state.repo.find_document_by_hash(kb_id=kb_id, file_hash=file_hash)
        if existing is not None:
            if dedup_strategy == "skip":
                return {
                    "document_id": int(existing["id"]),
                    "kb_id": kb_id,
                    "filename": existing["filename"],
                    "status": "completed",
                    "deduplicated": True,
                    "message": f"检测到同库已存在相同内容文档《{existing['filename']}》（SHA-256 一致），已自动跳过重复解析与向量化。",
                }
            if dedup_strategy == "replace":
                _, old_path = state.repo.delete_document_with_path(int(existing["id"]))
                _safe_unlink_upload(old_path)

        upload_dir = Path(get_settings().upload_dir)
        upload_dir.mkdir(parents=True, exist_ok=True)
        save_path = upload_dir / f"{kb_id}_{uuid.uuid4().hex[:8]}_{clean_name}"
        save_path.write_bytes(content)

        if async_mode:
            doc_record = state.ingestion.create_pending_document(
                file_path=save_path,
                kb_id=kb_id,
                filename=clean_name,
                parse_engine=parse_engine,
                chunk_strategy=chunk_strategy,
                storage_path=str(save_path),
                security_level=security_level,
            )
            doc_id = int(doc_record["id"])
            background_tasks.add_task(
                state.ingestion.process_document,
                doc_id=doc_id,
                kb_id=kb_id,
                file_path=save_path,
                filename=clean_name,
                parse_engine=parse_engine,
                chunk_strategy=chunk_strategy,
                max_pages=max_pages,
            )
            return {
                "document_id": doc_id,
                "kb_id": kb_id,
                "filename": clean_name,
                "parse_engine": parse_engine,
                "chunk_strategy": chunk_strategy,
                "status": "processing",
                "async_mode": True,
            }

        try:
            result = await run_in_threadpool(
                state.ingestion.ingest_file,
                file_path=save_path,
                kb_id=kb_id,
                filename=clean_name,
                parse_engine=parse_engine,
                chunk_strategy=chunk_strategy,
                max_pages=max_pages,
                storage_path=str(save_path),
                security_level=security_level,
            )
            return result
        except Exception as exc:
            raise HTTPException(status_code=500, detail=f"文档解析入库失败: {exc}") from exc

    @app.get("/api/v1/documents/{doc_id}/status")
    def get_document_status(
        doc_id: int,
        x_admin_key: Annotated[str | None, Header()] = None,
        authorization: Annotated[str | None, Header()] = None,
        x_internal_token: Annotated[str | None, Header()] = None,
    ) -> dict[str, Any]:
        _verify_admin_or_internal(x_admin_key, authorization, x_internal_token)
        row = state.repo.get_document_status(doc_id)
        if row is None:
            raise HTTPException(status_code=404, detail="文档不存在")
        total = int(row.get("page_count") or 0)
        done = int(row.get("processed_pages") or 0)
        if row["status"] == "completed":
            progress_pct = 100
        elif row["status"] == "indexing":
            progress_pct = 95
        else:
            progress_pct = round(done * 90 / total) if total > 0 else 10
        return {**row, "progress_pct": progress_pct}

    @app.get("/api/v1/documents/{doc_id}/chunks")
    def get_document_chunks(
        doc_id: int,
        x_admin_key: Annotated[str | None, Header()] = None,
        authorization: Annotated[str | None, Header()] = None,
        x_internal_token: Annotated[str | None, Header()] = None,
    ) -> dict[str, Any]:
        _verify_admin_or_internal(x_admin_key, authorization, x_internal_token)
        data = state.repo.get_document_chunks(doc_id)
        if data is None:
            raise HTTPException(status_code=404, detail="文档不存在")
        return data

    @app.delete("/api/v1/documents/{doc_id}")
    def delete_document(
        doc_id: int,
        x_admin_key: Annotated[str | None, Header()] = None,
        authorization: Annotated[str | None, Header()] = None,
    ) -> dict[str, Any]:
        _verify_admin_key(x_admin_key, authorization)
        ok, storage_path = state.repo.delete_document_with_path(doc_id)
        if not ok:
            raise HTTPException(status_code=404, detail="文档不存在")
        _safe_unlink_upload(storage_path)
        return {"deleted": True, "doc_id": doc_id}

    # ---------- 问答接口（同步 + SSE 流式）----------
    @app.post("/api/v1/chat")
    def chat_sync(
        body: ChatRequest,
        x_widget_key: Annotated[str | None, Header()] = None,
        x_admin_key: Annotated[str | None, Header()] = None,
        x_max_security_level: Annotated[str | None, Header()] = None,
        x_internal_token: Annotated[str | None, Header()] = None,
    ) -> dict[str, Any]:
        _verify_widget_key(x_widget_key, x_admin_key)
        max_sec = resolve_max_security_level(
            body_level=body.max_security_level,
            header_level=x_max_security_level,
            internal_token=x_internal_token,
            settings=get_settings(),
            x_admin_key=x_admin_key,
        )
        return state.chat.answer(
            question=body.question,
            kb_ids=body.kb_ids,
            retrieval_mode=body.retrieval_mode,
            use_rerank=body.use_rerank,
            use_parent_context=body.use_parent_context,
            top_k=body.top_k,
            top_n=body.top_n,
            refusal_threshold=body.refusal_threshold,
            max_per_doc=body.max_per_doc,
            use_query_rewrite=body.use_query_rewrite,
            use_semantic_cache=body.use_semantic_cache,
            user_id=body.user_id,
            max_security_level=max_sec,
        )

    @app.post("/api/v1/chat/stream")
    async def chat_stream(
        request: Request,
        body: ChatRequest,
        x_widget_key: Annotated[str | None, Header()] = None,
        x_admin_key: Annotated[str | None, Header()] = None,
        x_max_security_level: Annotated[str | None, Header()] = None,
        x_internal_token: Annotated[str | None, Header()] = None,
    ) -> StreamingResponse:
        _verify_widget_key(x_widget_key, x_admin_key)
        max_sec = resolve_max_security_level(
            body_level=body.max_security_level,
            header_level=x_max_security_level,
            internal_token=x_internal_token,
            settings=get_settings(),
            x_admin_key=x_admin_key,
        )
        sync_gen = state.chat.stream_answer(
            question=body.question,
            kb_ids=body.kb_ids,
            retrieval_mode=body.retrieval_mode,
            use_rerank=body.use_rerank,
            use_parent_context=body.use_parent_context,
            top_k=body.top_k,
            top_n=body.top_n,
            refusal_threshold=body.refusal_threshold,
            max_per_doc=body.max_per_doc,
            use_query_rewrite=body.use_query_rewrite,
            use_semantic_cache=body.use_semantic_cache,
            user_id=body.user_id,
            max_security_level=max_sec,
        )
        sentinel = object()

        def _safe_close_sync_gen() -> None:
            close_fn = getattr(sync_gen, "close", None)
            if callable(close_fn):
                try:
                    close_fn()
                except ValueError:
                    # 生成器正在工作线程收尾中，允许其自然退出
                    pass

        async def _disconnect_aware_stream():
            try:
                while True:
                    if await request.is_disconnected():
                        break
                    chunk = await run_in_threadpool(next, sync_gen, sentinel)
                    if chunk is sentinel:
                        break
                    if await request.is_disconnected():
                        break
                    yield chunk
            finally:
                await run_in_threadpool(_safe_close_sync_gen)

        return StreamingResponse(
            _disconnect_aware_stream(),
            media_type="text/event-stream; charset=utf-8",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "X-Accel-Buffering": "no",
            },
        )

    # ---------- 嵌入式客服插件公开配置（供官网 / 管理后台 / 小程序 / App 拉取）----------
    @app.get("/api/v1/widget/config")
    def widget_config() -> dict[str, Any]:
        s = get_settings()
        kbs = state.repo.list_knowledge_bases()
        return {
            "title": s.widget_title,
            "welcome": s.widget_welcome,
            "default_kb_ids": [int(k["id"]) for k in kbs[:1]],
            "suggested_questions": [
                "智检通系统对服务器内存和数据库有什么要求？",
                "运营角色和客服角色的权限有什么区别？",
                "可信人工智能白皮书提出了哪五项核心特征？",
            ],
            "supports_sse": True,
            "supports_sync_fallback": True,
            "auth_required": bool(s.widget_api_key),
        }

    # ---------- 检索策略调试台（展示四阶段分数变化）----------
    @app.post("/api/v1/debug/retrieve")
    def debug_retrieve(
        body: DebugRetrieveRequest,
        x_admin_key: Annotated[str | None, Header()] = None,
        authorization: Annotated[str | None, Header()] = None,
        x_max_security_level: Annotated[str | None, Header()] = None,
        x_internal_token: Annotated[str | None, Header()] = None,
    ) -> dict[str, Any]:
        _verify_admin_key(x_admin_key, authorization)
        max_sec = resolve_max_security_level(
            body_level=body.max_security_level,
            header_level=x_max_security_level,
            internal_token=x_internal_token,
            settings=get_settings(),
            x_admin_key=x_admin_key,
            authorization=authorization,
        )
        trace = state.retrieval.retrieve(
            query=body.query,
            kb_ids=body.kb_ids,
            retrieval_mode=body.retrieval_mode,
            use_rerank=body.use_rerank,
            top_k=body.top_k,
            top_n=body.top_n,
            refusal_threshold=body.refusal_threshold,
            max_per_doc=body.max_per_doc,
            enable_query_rewrite=body.use_query_rewrite,
            max_security_level=max_sec,
        )
        return {
            "query": trace.query,
            "retrieval_mode": trace.retrieval_mode,
            "use_rerank": trace.use_rerank,
            "bm25_backend": trace.bm25_backend,
            "top_score": trace.top_score,
            "is_refused": trace.is_refused,
            "refusal_reason": trace.refusal_reason,
            "rewritten_queries": trace.rewritten_queries,
            "timings_ms": trace.timings_ms,
            "dense_candidates": [asdict(c) for c in trace.dense_candidates],
            "bm25_candidates": [asdict(c) for c in trace.bm25_candidates],
            "fused_candidates": [asdict(c) for c in trace.fused_candidates],
            "final_candidates": [asdict(c) for c in trace.final_candidates],
        }

    # ---------- 问答审计日志与闭环反馈学习 ----------
    @app.get("/api/v1/logs")
    def list_logs(
        limit: int = Query(default=50, ge=1, le=200),
        x_admin_key: Annotated[str | None, Header()] = None,
        authorization: Annotated[str | None, Header()] = None,
    ) -> dict[str, Any]:
        _verify_admin_key(x_admin_key, authorization)
        return {"items": state.repo.list_qa_logs(limit=limit)}

    @app.post("/api/v1/logs/{log_id}/feedback")
    def submit_qa_feedback(
        log_id: int,
        body: QaFeedbackRequest,
        x_widget_key: Annotated[str | None, Header()] = None,
        x_admin_key: Annotated[str | None, Header()] = None,
    ) -> dict[str, Any]:
        _verify_widget_key(x_widget_key, x_admin_key)
        ok = state.repo.update_qa_feedback(log_id=log_id, rating=body.rating, note=body.note)
        if not ok:
            raise HTTPException(status_code=404, detail="问答日志不存在")
        return {"updated": True, "log_id": log_id, "rating": body.rating}

    @app.get("/api/v1/optimization/overview")
    def optimization_overview(
        limit: int = Query(default=500, ge=10, le=2000),
        x_admin_key: Annotated[str | None, Header()] = None,
        authorization: Annotated[str | None, Header()] = None,
    ) -> dict[str, Any]:
        _verify_admin_key(x_admin_key, authorization)
        return state.optimizer.get_overview(limit=limit)

    @app.post("/api/v1/optimization/draft-faq")
    def optimization_draft_faq(
        body: DraftFaqRequest,
        x_admin_key: Annotated[str | None, Header()] = None,
        authorization: Annotated[str | None, Header()] = None,
    ) -> dict[str, Any]:
        _verify_admin_key(x_admin_key, authorization)
        return state.optimizer.draft_faq_answer(
            question=body.question,
            kb_ids=body.kb_ids,
            feedback_note=body.feedback_note,
        )

    @app.post("/api/v1/optimization/learn-faq")
    def optimization_learn_faq(
        body: LearnFaqRequest,
        x_admin_key: Annotated[str | None, Header()] = None,
        authorization: Annotated[str | None, Header()] = None,
    ) -> dict[str, Any]:
        _verify_admin_key(x_admin_key, authorization)
        return state.optimizer.learn_faq(
            kb_id=body.kb_id,
            question=body.question,
            standard_answer=body.standard_answer,
            log_ids=body.log_ids,
        )

    @app.post("/api/v1/optimization/ignore-gap")
    def optimization_ignore_gap(
        body: IgnoreGapRequest,
        x_admin_key: Annotated[str | None, Header()] = None,
        authorization: Annotated[str | None, Header()] = None,
    ) -> dict[str, Any]:
        _verify_admin_key(x_admin_key, authorization)
        updated = state.repo.mark_qa_resolved(body.log_ids, status="ignored")
        return {"ignored": updated}

    @app.post("/api/v1/cache/clear")
    def clear_semantic_cache(
        kb_id: int | None = Query(default=None),
        x_admin_key: Annotated[str | None, Header()] = None,
        authorization: Annotated[str | None, Header()] = None,
    ) -> dict[str, Any]:
        _verify_admin_key(x_admin_key, authorization)
        cleared = state.repo.invalidate_semantic_cache(kb_id=kb_id)
        return {"cleared": cleared, "kb_id": kb_id}

    # ---------- 消融实验评测汇总 ----------
    @app.get("/api/v1/eval/summary")
    def get_eval_summary() -> dict[str, Any]:
        repo_summary = Path(__file__).resolve().parents[3] / "eval/results/ablation_summary.json"
        cwd_summary = Path("eval/results/ablation_summary.json")
        summary_path = repo_summary if repo_summary.exists() else cwd_summary
        if not summary_path.exists():
            return {"available": False, "summary": None}
        return {"available": True, "summary": json.loads(summary_path.read_text(encoding="utf-8"))}

    # 挂载全渠道外部客服对接路由与 v2 LangGraph Agent 路由
    app.include_router(build_channels_router(lambda: state.cs_orchestrator))
    app.include_router(build_agent_router(lambda: state.agent))

    return app


app = create_app()
