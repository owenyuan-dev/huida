"""问答、Widget 配置与检索调试路由。"""

from __future__ import annotations

from dataclasses import asdict
from typing import Annotated, Any

from fastapi import APIRouter, Header, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import StreamingResponse

from huida.api.agent_router import resolve_allowed_departments
from huida.api.helpers import (
    verify_admin_key as _verify_admin_key,
)
from huida.api.helpers import (
    verify_widget_key as _verify_widget_key,
)
from huida.api.middleware import (
    is_admin_request,
    is_trusted_internal_request,
    resolve_effective_kb_ids,
    resolve_max_security_level,
)
from huida.api.public_guard import enforce_public_quota
from huida.api.schemas import ChatRequest, DebugRetrieveRequest
from huida.api.state import state
from huida.config import get_settings


def build_chat_router() -> APIRouter:
    router = APIRouter(tags=["问答"])

    # ---------- 问答接口（同步 + SSE 流式）----------
    @router.post("/api/v1/chat")
    def chat_sync(
        request: Request,
        body: ChatRequest,
        x_widget_key: Annotated[str | None, Header()] = None,
        x_admin_key: Annotated[str | None, Header()] = None,
        authorization: Annotated[str | None, Header()] = None,
        x_allowed_departments: Annotated[str | None, Header()] = None,
        x_max_security_level: Annotated[str | None, Header()] = None,
        x_internal_token: Annotated[str | None, Header()] = None,
    ) -> dict[str, Any]:
        _verify_widget_key(x_widget_key, x_admin_key)
        settings = get_settings()
        trusted_request = is_trusted_internal_request(x_internal_token, settings) or is_admin_request(
            x_admin_key=x_admin_key,
            authorization=authorization,
            settings=settings,
        )
        if not trusted_request:
            enforce_public_quota(request, kind="chat")
        effective_kb_ids = resolve_effective_kb_ids(
            body.kb_ids,
            x_admin_key=x_admin_key,
            authorization=authorization,
            x_internal_token=x_internal_token,
            language=body.language,
        )
        allowed_depts = resolve_allowed_departments(
            body_departments=None,
            header_departments=x_allowed_departments,
            internal_token=x_internal_token,
            settings=get_settings(),
            x_admin_key=x_admin_key,
            authorization=authorization,
        )
        max_sec = resolve_max_security_level(
            body_level=body.max_security_level,
            header_level=x_max_security_level,
            internal_token=x_internal_token,
            settings=get_settings(),
            x_admin_key=x_admin_key,
            authorization=authorization,
        )
        return state.chat.answer(
            question=body.question,
            kb_ids=effective_kb_ids,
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
            allowed_departments=allowed_depts,
        )

    @router.post("/api/v1/chat/stream")
    async def chat_stream(
        request: Request,
        body: ChatRequest,
        x_widget_key: Annotated[str | None, Header()] = None,
        x_admin_key: Annotated[str | None, Header()] = None,
        authorization: Annotated[str | None, Header()] = None,
        x_allowed_departments: Annotated[str | None, Header()] = None,
        x_max_security_level: Annotated[str | None, Header()] = None,
        x_internal_token: Annotated[str | None, Header()] = None,
    ) -> StreamingResponse:
        _verify_widget_key(x_widget_key, x_admin_key)
        settings = get_settings()
        trusted_request = is_trusted_internal_request(x_internal_token, settings) or is_admin_request(
            x_admin_key=x_admin_key,
            authorization=authorization,
            settings=settings,
        )
        if not trusted_request:
            enforce_public_quota(request, kind="chat")
        effective_kb_ids = resolve_effective_kb_ids(
            body.kb_ids,
            x_admin_key=x_admin_key,
            authorization=authorization,
            x_internal_token=x_internal_token,
            language=body.language,
        )
        allowed_depts = resolve_allowed_departments(
            body_departments=None,
            header_departments=x_allowed_departments,
            internal_token=x_internal_token,
            settings=get_settings(),
            x_admin_key=x_admin_key,
            authorization=authorization,
        )
        max_sec = resolve_max_security_level(
            body_level=body.max_security_level,
            header_level=x_max_security_level,
            internal_token=x_internal_token,
            settings=get_settings(),
            x_admin_key=x_admin_key,
            authorization=authorization,
        )
        sync_gen = state.chat.stream_answer(
            question=body.question,
            kb_ids=effective_kb_ids,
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
            allowed_departments=allowed_depts,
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
    @router.get("/api/v1/widget/config")
    def widget_config() -> dict[str, Any]:
        s = get_settings()
        kbs = state.repo.list_knowledge_bases()
        pinned = s.public_kb_ids()
        default_kb_ids = pinned or [int(k["id"]) for k in kbs[:1]]
        return {
            "title": s.widget_title,
            "welcome": s.widget_welcome,
            "default_kb_ids": default_kb_ids,
            "public_kb_ids": pinned,
            "supports_contact_form": True,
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
    @router.post("/api/v1/debug/retrieve")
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
    return router
