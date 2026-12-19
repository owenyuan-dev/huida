"""联系表单 AI 分诊：一次低成本 LLM 调用生成分类、紧急度、摘要与建议回复。"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from typing import Any

from huida.providers.llm import LLMProvider

logger = logging.getLogger("huida.contact.triage")

_CATEGORIES = {"presale", "support", "technical", "cooperation", "billing", "other"}
_URGENCIES = {"low", "normal", "high", "urgent"}


@dataclass
class TriageResult:
    category: str = "other"
    urgency: str = "normal"
    summary: str = ""
    suggested_reply: str = ""


def _format_transcript(items: list[dict[str, Any]], limit: int = 12) -> str:
    lines: list[str] = []
    for item in items[-limit:]:
        role = "用户" if item.get("role") == "user" else "助手"
        content = str(item.get("content") or "").strip()
        if content:
            lines.append(f"{role}: {content[:800]}")
    return "\n".join(lines)[:6000]


def _extract_json(raw: str) -> dict[str, Any] | None:
    text = (raw or "").strip()
    start = text.find("{")
    end = text.rfind("}")
    if start < 0 or end <= start:
        return None
    try:
        parsed = json.loads(text[start : end + 1])
    except json.JSONDecodeError:
        return None
    return parsed if isinstance(parsed, dict) else None


class ContactTriage:
    def __init__(self, llm: LLMProvider) -> None:
        self.llm = llm

    def analyze(
        self,
        *,
        name: str,
        contact: str,
        message: str,
        transcript: list[dict[str, Any]],
        page_url: str = "",
        language: str = "zh",
    ) -> TriageResult:
        prompt = (
            "你是网站客服线索分诊助手。请阅读访客留言与最近对话，只输出一个 JSON 对象，"
            "字段为 category（presale/support/technical/cooperation/billing/other）、"
            "urgency（low/normal/high/urgent）、summary（不超过 80 字）、"
            "suggested_reply（不超过 160 字，中文，礼貌且可执行）。不要输出 Markdown。\n\n"
            f"访客称呼：{name}\n联系方式：{contact}\n页面：{page_url}\n语言：{language}\n"
            f"留言：{message}\n\n最近对话：\n{_format_transcript(transcript) or '（无）'}"
        )
        try:
            raw = self.llm.chat(
                [{"role": "user", "content": prompt}],
                temperature=0.2,
                max_tokens=600,
            )
            data = _extract_json(raw)
            if not data:
                return self._fallback(message)
            category = str(data.get("category") or "other").strip().lower()
            urgency = str(data.get("urgency") or "normal").strip().lower()
            return TriageResult(
                category=category if category in _CATEGORIES else "other",
                urgency=urgency if urgency in _URGENCIES else "normal",
                summary=str(data.get("summary") or "").strip()[:200],
                suggested_reply=str(data.get("suggested_reply") or "").strip()[:400],
            )
        except Exception as exc:  # noqa: BLE001
            logger.warning("Contact triage failed: %s", exc)
            return self._fallback(message)

    @staticmethod
    def _fallback(message: str) -> TriageResult:
        return TriageResult(summary=message.strip()[:120], suggested_reply="")
