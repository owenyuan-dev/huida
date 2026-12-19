"""公网联系表单：对话记录 + 联系方式落库、AI 分诊、Telegram 通知与管理员查询。"""

from __future__ import annotations

import csv
import hashlib
import io
from typing import Annotated, Any
from urllib.parse import urlparse

from fastapi import APIRouter, BackgroundTasks, Header, HTTPException, Query, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import StreamingResponse

from huida.api.helpers import verify_admin_key as _verify_admin_key
from huida.api.helpers import verify_widget_key as _verify_widget_key
from huida.api.public_guard import client_ip, enforce_public_quota
from huida.api.schemas import ContactRequestIn, ContactStatusUpdate
from huida.api.state import state
from huida.config import get_settings
from huida.contact.service import process_contact_request


def _clean_page_url(raw: str) -> str:
    value = (raw or "").strip()
    if not value:
        return ""
    parsed = urlparse(value)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        return ""
    return value[:500]


def _hash_ip(ip: str) -> str:
    salt = get_settings().internal_api_token or get_settings().widget_api_key or "huida"
    return hashlib.sha256(f"{ip}:{salt}".encode()).hexdigest()[:32]


def build_contact_router() -> APIRouter:
    router = APIRouter(tags=["联系表单"])

    @router.post("/api/v1/contact")
    async def submit_contact(
        request: Request,
        background_tasks: BackgroundTasks,
        body: ContactRequestIn,
        x_widget_key: Annotated[str | None, Header()] = None,
        x_admin_key: Annotated[str | None, Header()] = None,
    ) -> dict[str, Any]:
        _verify_widget_key(x_widget_key, x_admin_key)

        # 蜜罐命中：返回通用成功，避免垃圾提交者探测规则
        if body.website.strip():
            return {"request_id": 0, "status": "received"}
        if not body.consent:
            raise HTTPException(status_code=400, detail="请先同意隐私说明")

        await enforce_public_quota(request, kind="contact")
        ip = client_ip(request, get_settings())
        record = await run_in_threadpool(
            state.repo.create_contact_request,
            name=body.name.strip(),
            contact=body.contact.strip(),
            message=body.message.strip(),
            transcript=[item.model_dump() for item in body.transcript[-20:]],
            page_url=_clean_page_url(body.page_url),
            language=body.language,
            source=body.source,
            ip_hash=_hash_ip(ip),
            user_agent=(request.headers.get("user-agent") or "")[:300],
        )
        request_id = int(record["id"])
        background_tasks.add_task(process_contact_request, request_id)
        return {"request_id": request_id, "status": "received"}

    @router.get("/api/v1/contact")
    def list_contacts(
        status: Annotated[str | None, Query()] = None,
        limit: Annotated[int, Query(ge=1, le=200)] = 50,
        offset: Annotated[int, Query(ge=0)] = 0,
        x_admin_key: Annotated[str | None, Header()] = None,
        authorization: Annotated[str | None, Header()] = None,
    ) -> dict[str, Any]:
        _verify_admin_key(x_admin_key, authorization)
        items = state.repo.list_contact_requests(status=status, limit=limit, offset=offset)
        return {"items": items, "limit": limit, "offset": offset}

    @router.patch("/api/v1/contact/{request_id}")
    def update_contact(
        request_id: int,
        body: ContactStatusUpdate,
        x_admin_key: Annotated[str | None, Header()] = None,
        authorization: Annotated[str | None, Header()] = None,
    ) -> dict[str, Any]:
        _verify_admin_key(x_admin_key, authorization)
        item = state.repo.update_contact_status(request_id, body.status)
        if item is None:
            raise HTTPException(status_code=404, detail="联系记录不存在")
        return {"item": item}

    @router.get("/api/v1/contact/export.csv")
    def export_contacts(
        x_admin_key: Annotated[str | None, Header()] = None,
        authorization: Annotated[str | None, Header()] = None,
    ) -> StreamingResponse:
        _verify_admin_key(x_admin_key, authorization)
        items = state.repo.list_contact_requests(limit=200, offset=0)
        buffer = io.StringIO()
        buffer.write("\ufeff")
        writer = csv.writer(buffer)
        writer.writerow(
            ["ID", "称呼", "联系方式", "留言", "分类", "紧急度", "AI摘要", "建议回复", "状态", "页面", "时间"]
        )
        for item in items:
            writer.writerow(
                [
                    item.get("id"),
                    item.get("name"),
                    item.get("contact"),
                    item.get("message"),
                    item.get("ai_category"),
                    item.get("ai_urgency"),
                    item.get("ai_summary"),
                    item.get("ai_suggested_reply"),
                    item.get("status"),
                    item.get("page_url"),
                    item.get("created_at"),
                ]
            )
        buffer.seek(0)
        return StreamingResponse(
            iter([buffer.getvalue()]),
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": 'attachment; filename="contact-requests.csv"'},
        )

    return router
