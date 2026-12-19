"""确定性 Stub 模型：零外部依赖的 Embedding / Rerank / LLM，仅限开发与 CI。"""

from __future__ import annotations

import hashlib
import math
import re
from dataclasses import dataclass
from typing import Any

import jieba

_CJK_RE = re.compile(r"[\u4e00-\u9fff]")


def stub_text_tokens(text: str) -> list[str]:
    """中英混合分词 + 中文 bigram，保证同义短查询与文档存在稳定词面重叠。"""
    normalized = (text or "").lower()
    tokens = [
        token.strip()
        for token in jieba.lcut(normalized)
        if token.strip() and not re.fullmatch(r"\W+", token.strip())
    ]
    chinese = "".join(_CJK_RE.findall(normalized))
    tokens.extend(chinese[idx : idx + 2] for idx in range(max(0, len(chinese) - 1)))
    return tokens


def stub_embedding(text: str, dimensions: int = 1024) -> list[float]:
    """特征哈希向量：同一文本恒定，共享词项产生正余弦相似度。"""
    vector = [0.0] * dimensions
    for token in stub_text_tokens(text):
        digest = hashlib.blake2b(token.encode("utf-8"), digest_size=8).digest()
        index = int.from_bytes(digest[:4], "big") % dimensions
        sign = 1.0 if digest[4] & 1 else -1.0
        vector[index] += sign * (1.0 + min(len(token), 16) * 0.1)
    norm = math.sqrt(sum(value * value for value in vector)) or 1.0
    return [value / norm for value in vector]


@dataclass
class StubRerankItem:
    index: int
    relevance_score: float


def stub_rerank(query: str, documents: list[str], top_n: int = 5) -> list[StubRerankItem]:
    """基于特征哈希余弦相似度的确定性重排：相关文档高分，无关文档落入拒答阈值以下。"""
    query_vec = stub_embedding(query)
    scored: list[StubRerankItem] = []
    for index, document in enumerate(documents):
        doc_vec = stub_embedding(document)
        similarity = sum(left * right for left, right in zip(query_vec, doc_vec, strict=True))
        exact_bonus = 0.05 if query.strip() and query.strip() in document else 0.0
        scored.append(
            StubRerankItem(
                index=index,
                relevance_score=min(1.0, max(0.0, similarity) * 1.9 + exact_bonus),
            )
        )
    scored.sort(key=lambda item: item.relevance_score, reverse=True)
    return scored[: max(1, top_n)]


def stub_chat_answer(messages: list[dict[str, Any]]) -> str:
    """确定性答复：回显最后一条用户消息并明确标注 Stub，避免伪装真实模型。"""
    user_text = ""
    for message in reversed(messages):
        if message.get("role") == "user":
            user_text = str(message.get("content") or "")
            break
    preview = " ".join(user_text.split())[:400]
    return f"【Stub 模型·确定性离线答复】已接收请求：{preview}"


def stub_stream_tokens(text: str, *, chunk_size: int = 12) -> list[str]:
    """按固定字符块输出 Stub 文本，仅用于离线链路验证，不宣称真实 Token。"""
    return [text[idx : idx + chunk_size] for idx in range(0, len(text), chunk_size)] or [""]
