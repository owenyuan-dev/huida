"""知识库与文档管理路由。"""

from __future__ import annotations

import hashlib
import uuid
from pathlib import Path
from typing import Annotated, Any, Literal
from urllib.parse import urlparse

from fastapi import APIRouter, BackgroundTasks, File, Form, Header, HTTPException, Query, UploadFile
from fastapi.concurrency import run_in_threadpool

from huida.api.helpers import (
    read_upload_bounded as _read_upload_bounded,
)
from huida.api.helpers import (
    safe_unlink_upload as _safe_unlink_upload,
)
from huida.api.helpers import (
    sanitize_filename as _sanitize_filename,
)
from huida.api.helpers import (
    verify_admin_key as _verify_admin_key,
)
from huida.api.helpers import (
    verify_admin_or_internal as _verify_admin_or_internal,
)
from huida.api.schemas import KnowledgeBaseCreate
from huida.api.state import state
from huida.config import get_settings


def _validate_source_url(raw: str) -> str:
    """只允许 http/https 来源链接，防止写入 javascript:/data: 等危险协议。"""
    value = (raw or "").strip()
    if not value:
        return ""
    if len(value) > 500:
        raise HTTPException(status_code=400, detail="source_url 长度不能超过 500 字符")
    parsed = urlparse(value)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise HTTPException(status_code=400, detail="source_url 必须是合法的 http/https 链接")
    return value


def build_knowledge_router() -> APIRouter:
    router = APIRouter(tags=["知识库与文档"])

    # ---------- 知识库管理 ----------
    @router.get("/api/v1/kbs")
    def list_kbs(
        x_admin_key: Annotated[str | None, Header()] = None,
        authorization: Annotated[str | None, Header()] = None,
    ) -> dict[str, Any]:
        # 知识库名称/描述属于管理信息；公开挂件使用服务端固定的 PUBLIC_WIDGET_KB_IDS，不依赖此接口。
        _verify_admin_key(x_admin_key, authorization)
        return {"items": state.repo.list_knowledge_bases()}

    @router.post("/api/v1/kbs")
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

    # ---------- 文档上传与切片管理 ----------
    @router.get("/api/v1/documents")
    def list_documents(
        kb_id: int | None = Query(default=None),
        x_admin_key: Annotated[str | None, Header()] = None,
        authorization: Annotated[str | None, Header()] = None,
        x_internal_token: Annotated[str | None, Header()] = None,
    ) -> dict[str, Any]:
        _verify_admin_or_internal(x_admin_key, authorization, x_internal_token)
        state.repo.fail_stale_documents()
        return {"items": state.repo.list_documents(kb_id=kb_id)}

    @router.post("/api/v1/documents/upload")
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
        source_url: Annotated[str, Form()] = "",
        x_admin_key: Annotated[str | None, Header()] = None,
        authorization: Annotated[str | None, Header()] = None,
    ) -> dict[str, Any]:
        _verify_admin_key(x_admin_key, authorization)
        if not file.filename:
            raise HTTPException(status_code=400, detail="文件名不能为空")

        clean_name = _sanitize_filename(file.filename)
        clean_source_url = _validate_source_url(source_url)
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
                source_url=clean_source_url,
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
                source_url=clean_source_url,
            )
            return result
        except Exception as exc:
            raise HTTPException(status_code=500, detail=f"文档解析入库失败: {exc}") from exc

    @router.get("/api/v1/documents/{doc_id}/status")
    def get_document_status(
        doc_id: int,
        x_admin_key: Annotated[str | None, Header()] = None,
        authorization: Annotated[str | None, Header()] = None,
        x_internal_token: Annotated[str | None, Header()] = None,
    ) -> dict[str, Any]:
        _verify_admin_or_internal(x_admin_key, authorization, x_internal_token)
        state.repo.fail_stale_documents()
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

    @router.get("/api/v1/documents/{doc_id}/chunks")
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

    @router.post("/api/v1/documents/{doc_id}/retry")
    def retry_document(
        doc_id: int,
        background_tasks: BackgroundTasks,
        x_admin_key: Annotated[str | None, Header()] = None,
        authorization: Annotated[str | None, Header()] = None,
    ) -> dict[str, Any]:
        """一键重试失败/中断的文档解析任务；原始文件不存在时要求重新上传。"""
        _verify_admin_key(x_admin_key, authorization)
        state.repo.fail_stale_documents()
        row = state.repo.get_document_for_retry(doc_id)
        if row is None:
            raise HTTPException(status_code=404, detail="文档不存在")
        if row.get("status") != "failed":
            raise HTTPException(status_code=409, detail=f"仅失败文档可重试，当前状态: {row.get('status')}")
        storage_path = str(row.get("storage_path") or "").strip()
        if not storage_path or not Path(storage_path).is_file():
            raise HTTPException(status_code=400, detail="原始文件不存在，请重新上传文档")

        state.repo.update_document_status(doc_id=doc_id, status="processing", error_message="")
        background_tasks.add_task(
            state.ingestion.process_document,
            doc_id=doc_id,
            kb_id=int(row["kb_id"]),
            file_path=Path(storage_path),
            filename=str(row["filename"]),
            parse_engine=str(row["parse_engine"]),
            chunk_strategy=str(row["chunk_strategy"]),
        )
        return {"document_id": doc_id, "status": "processing", "retried": True}

    @router.delete("/api/v1/documents/{doc_id}")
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
    return router
