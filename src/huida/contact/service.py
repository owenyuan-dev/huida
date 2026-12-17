"""联系表单后台处理：AI 分诊 → 保存结果 → Telegram 通知。"""

from __future__ import annotations

import logging

from huida.api.state import state
from huida.config import get_settings
from huida.contact.notify import TelegramNotifier
from huida.contact.triage import ContactTriage

logger = logging.getLogger("huida.contact.service")


def process_contact_request(request_id: int) -> None:
    record = state.repo.get_contact_request(request_id)
    if record is None:
        return
    transcript = record.get("transcript_json") or []
    if not isinstance(transcript, list):
        transcript = []

    triage_error = ""
    try:
        triage = ContactTriage(state.chat.llm_provider).analyze(
            name=str(record.get("name") or ""),
            contact=str(record.get("contact") or ""),
            message=str(record.get("message") or ""),
            transcript=transcript,
            page_url=str(record.get("page_url") or ""),
            language=str(record.get("language") or "zh"),
        )
        state.repo.save_contact_triage(
            request_id=request_id,
            category=triage.category,
            urgency=triage.urgency,
            summary=triage.summary,
            suggested_reply=triage.suggested_reply,
        )
    except Exception as exc:  # noqa: BLE001
        triage_error = str(exc)[:500]
        logger.exception("Contact triage failed for request_id=%s", request_id)

    updated = state.repo.get_contact_request(request_id) or record
    settings = get_settings()
    notifier = TelegramNotifier(
        settings.telegram_bot_token,
        settings.telegram_chat_id,
        enabled=settings.contact_notify_enabled,
    )
    if notifier.send_contact(updated):
        state.repo.mark_contact_notified(request_id)
    if triage_error:
        state.repo.save_contact_triage(
            request_id=request_id,
            category=str(updated.get("ai_category") or "other"),
            urgency=str(updated.get("ai_urgency") or "normal"),
            summary=str(updated.get("ai_summary") or updated.get("message") or "")[:200],
            suggested_reply=str(updated.get("ai_suggested_reply") or ""),
            error=triage_error,
        )
