"""Telegram 联系表单通知：失败只记日志，不阻塞落库。"""

from __future__ import annotations

import html
import logging
from typing import Any

import httpx

logger = logging.getLogger("huida.contact.notify")


class TelegramNotifier:
    def __init__(self, token: str, chat_id: str, *, enabled: bool = True) -> None:
        self.token = token.strip()
        self.chat_id = chat_id.strip()
        self.enabled = bool(enabled and self.token and self.chat_id)

    def send_contact(self, record: dict[str, Any]) -> bool:
        if not self.enabled:
            return False
        message = self._format(record)
        try:
            with httpx.Client(timeout=10.0) as client:
                response = client.post(
                    f"https://api.telegram.org/bot{self.token}/sendMessage",
                    json={
                        "chat_id": self.chat_id,
                        "text": message[:4000],
                        "parse_mode": "HTML",
                        "disable_web_page_preview": True,
                    },
                )
            if response.status_code >= 400:
                logger.warning("Telegram notify failed: %s %s", response.status_code, response.text[:200])
                return False
            return True
        except Exception as exc:  # noqa: BLE001
            logger.warning("Telegram notify error: %s", exc)
            return False

    @staticmethod
    def _format(record: dict[str, Any]) -> str:
        def esc(value: Any) -> str:
            return html.escape(str(value or ""))

        lines = [
            "<b>新的网站联系表单</b>",
            f"称呼：{esc(record.get('name'))}",
            f"联系方式：{esc(record.get('contact'))}",
            f"分类：{esc(record.get('ai_category') or '未分诊')} / 紧急度：{esc(record.get('ai_urgency') or '-')}",
            f"摘要：{esc(record.get('ai_summary') or record.get('message'))}",
            f"留言：{esc(record.get('message'))}",
        ]
        if record.get("ai_suggested_reply"):
            lines.append(f"建议回复：{esc(record.get('ai_suggested_reply'))}")
        if record.get("page_url"):
            lines.append(f"页面：{esc(record.get('page_url'))}")
        lines.append(f"记录 ID：{esc(record.get('id'))}")
        return "\n".join(lines)
