"""健康检查、审计反馈、优化闭环与评测汇总路由。"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Annotated, Any

from fastapi import APIRouter, Header, HTTPException, Query

from huida.api.helpers import (
    verify_admin_key as _verify_admin_key,
)
from huida.api.helpers import (
    verify_widget_key as _verify_widget_key,
)
from huida.api.schemas import (
    DraftFaqRequest,
    IgnoreGapRequest,
    LearnFaqRequest,
    QaFeedbackRequest,
    SqlGuardProbeRequest,
)
from huida.api.state import state
from huida.config import get_settings
from huida.text2sql.sql_guard import validate_readonly_sql


def build_ops_router() -> APIRouter:
    router = APIRouter(tags=["运维与反馈"])

    @router.post("/api/v1/debug/sql-guard")
    def debug_sql_guard(
        body: SqlGuardProbeRequest,
        x_admin_key: Annotated[str | None, Header()] = None,
        authorization: Annotated[str | None, Header()] = None,
    ) -> dict[str, Any]:
        """管理员探针：对指定 SQL 执行部署态只读/部门 ACL 守卫校验。"""
        _verify_admin_key(x_admin_key, authorization)
        result = validate_readonly_sql(
            body.sql,
            allowed_departments=body.allowed_departments,
            max_limit=body.max_limit,
        )
        return {
            "ok": result.ok,
            "blocked": not result.ok,
            "reason": result.reason,
            "normalized_sql": result.normalized_sql,
        }

    @router.get("/api/v1/health")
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

    # ---------- 问答审计日志与闭环反馈学习 ----------
    @router.get("/api/v1/logs")
    def list_logs(
        limit: int = Query(default=50, ge=1, le=200),
        x_admin_key: Annotated[str | None, Header()] = None,
        authorization: Annotated[str | None, Header()] = None,
    ) -> dict[str, Any]:
        _verify_admin_key(x_admin_key, authorization)
        return {"items": state.repo.list_qa_logs(limit=limit)}

    @router.post("/api/v1/logs/{log_id}/feedback")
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

    @router.get("/api/v1/optimization/overview")
    def optimization_overview(
        limit: int = Query(default=500, ge=10, le=2000),
        x_admin_key: Annotated[str | None, Header()] = None,
        authorization: Annotated[str | None, Header()] = None,
    ) -> dict[str, Any]:
        _verify_admin_key(x_admin_key, authorization)
        return state.optimizer.get_overview(limit=limit)

    @router.post("/api/v1/optimization/draft-faq")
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

    @router.post("/api/v1/optimization/learn-faq")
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

    @router.post("/api/v1/optimization/ignore-gap")
    def optimization_ignore_gap(
        body: IgnoreGapRequest,
        x_admin_key: Annotated[str | None, Header()] = None,
        authorization: Annotated[str | None, Header()] = None,
    ) -> dict[str, Any]:
        _verify_admin_key(x_admin_key, authorization)
        updated = state.repo.mark_qa_resolved(body.log_ids, status="ignored")
        return {"ignored": updated}

    @router.post("/api/v1/cache/clear")
    def clear_semantic_cache(
        kb_id: int | None = Query(default=None),
        x_admin_key: Annotated[str | None, Header()] = None,
        authorization: Annotated[str | None, Header()] = None,
    ) -> dict[str, Any]:
        _verify_admin_key(x_admin_key, authorization)
        cleared = state.repo.invalidate_semantic_cache(kb_id=kb_id)
        return {"cleared": cleared, "kb_id": kb_id}

    # ---------- 消融实验评测汇总 ----------
    @router.get("/api/v1/eval/summary")
    def get_eval_summary() -> dict[str, Any]:
        repo_summary = Path(__file__).resolve().parents[3] / "eval/results/ablation_summary.json"
        cwd_summary = Path("eval/results/ablation_summary.json")
        summary_path = repo_summary if repo_summary.exists() else cwd_summary
        if not summary_path.exists():
            return {"available": False, "summary": None}
        return {"available": True, "summary": json.loads(summary_path.read_text(encoding="utf-8"))}
    return router
