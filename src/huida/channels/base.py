"""多渠道客服统一消息模型、幂等去重、多轮会话记忆、话术清洗与智能转人工编排器。"""

from __future__ import annotations

import re
import threading
import time
from collections import deque
from dataclasses import dataclass, field
from typing import Any, Literal

from huida.generation.chat import ChatService

ChannelType = Literal[
    "wecom",
    "wecom_kf",
    "wechat_mp",
    "douyin",
    "doudian",
    "ecommerce",
    "feishu",
    "dingtalk",
    "web_widget",
    "uniapp",
]

# 命中以下高风险或显式诉求词时，跳过大模型生成，毫秒级直接转接人工客服
HUMAN_HANDOFF_KEYWORDS: tuple[str, ...] = (
    "转人工",
    "人工客服",
    "找人工",
    "人工处理",
    "人工专员",
    "投诉",
    "维权",
    "举报",
    "退款纠纷",
    "工商投诉",
    "12315",
    "差评",
)

DEFAULT_HANDOFF_MESSAGE = (
    "您好，已为您转接人工客服专员，请稍候，我们的客服同事会尽快为您核实处理。"
)


@dataclass
class ChannelMessage:
    channel: ChannelType
    external_user_id: str
    content: str
    session_id: str = ""
    msg_id: str = ""
    kb_ids: list[int] | None = None
    order_context: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class ChannelReply:
    answer: str
    plain_text: str
    is_refused: bool
    need_handoff: bool
    handoff_reason: str = ""
    citations: list[dict[str, Any]] = field(default_factory=list)
    top_score: float | None = None
    latency_ms: int = 0
    deduplicated: bool = False


class MessageDeduplicator:
    """线程安全 TTL 消息幂等去重器，防止企微/微信/抖音/抖店回调超时重试引发重复回复。"""

    def __init__(self, ttl_seconds: int = 600, max_size: int = 5000) -> None:
        self.ttl_seconds = ttl_seconds
        self.max_size = max_size
        self._seen: dict[str, float] = {}
        self._lock = threading.Lock()

    def is_duplicate(self, key: str) -> bool:
        """若 key 已在 TTL 内处理过则返回 True，否则记录并返回 False。"""
        if not key:
            return False
        now = time.monotonic()
        with self._lock:
            # 惰性清理过期项
            if len(self._seen) >= self.max_size:
                expired = [k for k, ts in self._seen.items() if now - ts > self.ttl_seconds]
                for k in expired:
                    self._seen.pop(k, None)
                if len(self._seen) >= self.max_size:
                    # 仍超限时裁剪最早一半
                    oldest = sorted(self._seen.items(), key=lambda x: x[1])[: self.max_size // 2]
                    for k, _ in oldest:
                        self._seen.pop(k, None)

            prev = self._seen.get(key)
            if prev is not None and (now - prev) <= self.ttl_seconds:
                return True
            self._seen[key] = now
            return False


class ChannelSessionMemory:
    """按渠道访客维度的轻量多轮会话短期记忆，用于指代消解（如“那运费谁出？”）。"""

    def __init__(self, max_turns: int = 3, ttl_seconds: int = 1800, max_sessions: int = 5000) -> None:
        self.max_turns = max_turns
        self.ttl_seconds = ttl_seconds
        self.max_sessions = max_sessions
        self._sessions: dict[str, tuple[float, deque[tuple[str, str]]]] = {}
        self._lock = threading.Lock()

    def get_history_summary(self, session_key: str) -> str:
        if not session_key:
            return ""
        now = time.monotonic()
        with self._lock:
            entry = self._sessions.get(session_key)
            if not entry:
                return ""
            updated_at, turns = entry
            if now - updated_at > self.ttl_seconds or not turns:
                self._sessions.pop(session_key, None)
                return ""
            lines: list[str] = []
            for q, a in turns:
                short_a = a[:120].replace("\n", " ")
                lines.append(f"问:{q[:80]} / 答:{short_a}")
            return " | ".join(lines)

    def append_turn(self, session_key: str, question: str, answer: str) -> None:
        if not session_key:
            return
        now = time.monotonic()
        with self._lock:
            if session_key not in self._sessions and len(self._sessions) >= self.max_sessions:
                expired = [k for k, (ts, _) in self._sessions.items() if now - ts > self.ttl_seconds]
                for k in expired:
                    self._sessions.pop(k, None)
                if len(self._sessions) >= self.max_sessions:
                    oldest = sorted(self._sessions.items(), key=lambda x: x[1][0])[: self.max_sessions // 2]
                    for k, _ in oldest:
                        self._sessions.pop(k, None)
            entry = self._sessions.get(session_key)
            turns = entry[1] if entry else deque(maxlen=self.max_turns)
            turns.append((question.strip(), answer.strip()))
            self._sessions[session_key] = (now, turns)


def detect_explicit_handoff(text: str) -> str | None:
    """检测用户是否显式要求转人工或涉及客诉/维权高风险意图。"""
    normalized = (text or "").strip().lower()
    for kw in HUMAN_HANDOFF_KEYWORDS:
        if kw in normalized:
            return f"explicit_keyword:{kw}"
    return None


def strip_markdown_for_im(
    text: str,
    citations: list[dict[str, Any]] | None = None,
    *,
    max_len: int = 600,
    append_source: bool = True,
) -> str:
    """将 Markdown 格式回答清洗为适合企微/微信/抖音/电商 IM 窗口阅读的纯文本。"""
    cleaned = text or ""
    cleaned = re.sub(r"```[a-zA-Z0-9_-]*\n?", "", cleaned)
    cleaned = cleaned.replace("```", "")
    cleaned = re.sub(r"^\s*#{1,6}\s+", "", cleaned, flags=re.MULTILINE)
    cleaned = re.sub(r"\*\*(.+?)\*\*", r"\1", cleaned)
    cleaned = re.sub(r"`([^`]+)`", r"\1", cleaned)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned).strip()

    suffix = ""
    if append_source and citations:
        unique_sources: list[str] = []
        seen: set[str] = set()
        for c in citations[:2]:
            fname = str(c.get("filename") or "").strip()
            page = c.get("page_no")
            label = f"《{fname}》P{page}" if page else f"《{fname}》"
            if fname and label not in seen:
                seen.add(label)
                unique_sources.append(label)
        if unique_sources:
            suffix = f"\n（参考依据：{'、'.join(unique_sources)}）"

    budget = max(80, max_len - len(suffix))
    if len(cleaned) > budget:
        cleaned = cleaned[: budget - 1].rstrip() + "…"
    return cleaned + suffix


def parse_kb_ids_csv(raw: str) -> list[int] | None:
    """将逗号分隔的知识库 ID 配置字符串解析为整型列表。"""
    if not raw or not raw.strip():
        return None
    ids: list[int] = []
    for part in raw.split(","):
        part = part.strip()
        if part.isdigit() and int(part) > 0:
            ids.append(int(part))
    return ids or None


class CustomerServiceOrchestrator:
    """全渠道客服编排器：统一幂等去重、多轮指代上下文、意图护栏、RAG 检索问答与转人工判定。"""

    def __init__(self, chat_service: ChatService) -> None:
        self.chat_service = chat_service
        self.deduplicator = MessageDeduplicator()
        self.memory = ChannelSessionMemory()

    def is_duplicate_message(self, channel: str, msg_id: str) -> bool:
        if not msg_id:
            return False
        return self.deduplicator.is_duplicate(f"{channel}:{msg_id}")

    def handle_message(
        self,
        msg: ChannelMessage,
        *,
        max_plain_len: int = 500,
        append_source: bool = True,
        use_session_memory: bool = True,
    ) -> ChannelReply:
        if msg.msg_id and self.is_duplicate_message(msg.channel, msg.msg_id):
            return ChannelReply(
                answer="",
                plain_text="",
                is_refused=False,
                need_handoff=False,
                deduplicated=True,
            )

        content = (msg.content or "").strip()
        if not content:
            return ChannelReply(
                answer="您好，请发送文字描述您的问题，我将基于企业知识库为您解答。",
                plain_text="您好，请发送文字描述您的问题，我将基于企业知识库为您解答。",
                is_refused=False,
                need_handoff=False,
            )

        # 1. 高风险客诉 / 显式人工诉求拦截
        handoff_hit = detect_explicit_handoff(content)
        if handoff_hit:
            return ChannelReply(
                answer=DEFAULT_HANDOFF_MESSAGE,
                plain_text=DEFAULT_HANDOFF_MESSAGE,
                is_refused=False,
                need_handoff=True,
                handoff_reason=handoff_hit,
            )

        # 2. 拼接多轮会话记忆与业务/订单上下文
        session_key = f"{msg.channel}:{msg.session_id or msg.external_user_id}"
        context_parts: list[str] = []
        if msg.order_context:
            context_parts.append(f"业务上下文:{msg.order_context}")
        if use_session_memory:
            history_summary = self.memory.get_history_summary(session_key)
            if history_summary:
                context_parts.append(f"近期对话:{history_summary}")

        enriched_question = (
            f"[{' | '.join(context_parts)}] 当前问题:{content}"
            if context_parts
            else content
        )
        result = self.chat_service.answer(
            question=enriched_question,
            kb_ids=msg.kb_ids,
            retrieval_mode="hybrid",
            use_rerank=True,
            use_parent_context=True,
            use_query_rewrite=True,
            use_semantic_cache=True,
            user_id=f"{msg.channel}:{msg.external_user_id}",
        )

        is_refused = bool(result.get("is_refused"))
        answer = str(result.get("answer") or "")
        citations = list(result.get("citations") or [])
        timings = result.get("timings_ms") or {}
        latency_ms = int(timings.get("total_ms") or 0)

        need_handoff = is_refused
        handoff_reason = str(result.get("refusal_reason") or "") if is_refused else ""

        if is_refused:
            plain = (
                "抱歉，当前知识库暂未收录该问题的确切答复，为避免给您造成误导，"
                "已为您标记转接人工客服专员处理。"
            )
        else:
            plain = strip_markdown_for_im(
                answer,
                citations,
                max_len=max_plain_len,
                append_source=append_source,
            )
            if use_session_memory:
                self.memory.append_turn(session_key, content, plain)

        return ChannelReply(
            answer=answer,
            plain_text=plain,
            is_refused=is_refused,
            need_handoff=need_handoff,
            handoff_reason=handoff_reason,
            citations=citations,
            top_score=result.get("top_score"),
            latency_ms=latency_ms,
        )
