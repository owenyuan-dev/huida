"""OpenAI 兼容大语言模型客户端（支持百炼 DeepSeek-V3 / DeepSeek 官方 / 智谱 GLM）。"""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

from openai import OpenAI

from kb_qa.config import ProviderName, Settings
from kb_qa.providers.retry import retry_on_transient


class LLMProvider:
    """统一的同步与流式对话生成接口。"""

    def __init__(
        self,
        settings: Settings,
        provider: ProviderName | None = None,
        *,
        for_judge: bool = False,
    ) -> None:
        self.settings = settings
        self.provider = provider
        api_key, base_url, model = settings.get_llm_config(provider, for_judge=for_judge)
        self.model = model
        self.base_url = base_url
        self._client = OpenAI(api_key=api_key or "missing-key", base_url=base_url, timeout=120.0)

    def chat(
        self,
        messages: list[dict[str, Any]],
        temperature: float = 0.1,
        max_tokens: int = 4096,
    ) -> str:
        resp = retry_on_transient(
            lambda: self._client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens,
            ),
            op_name="llm_chat",
        )
        content = (resp.choices[0].message.content or "").strip()
        # 容错兜底：推理模型偶发因思考链耗尽 max_tokens 导致 content 为空时，自动翻倍额度重试一次
        if not content and resp.choices[0].finish_reason == "length":
            retry_resp = retry_on_transient(
                lambda: self._client.chat.completions.create(
                    model=self.model,
                    messages=messages,
                    temperature=temperature,
                    max_tokens=min(max_tokens * 2, 8192),
                ),
                op_name="llm_chat_retry_length",
            )
            content = (retry_resp.choices[0].message.content or "").strip()
        return content

    def stream_chat(
        self,
        messages: list[dict[str, Any]],
        temperature: float = 0.1,
        max_tokens: int = 4096,
    ) -> Iterator[str]:
        stream = retry_on_transient(
            lambda: self._client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens,
                stream=True,
            ),
            op_name="llm_stream_chat",
        )
        with stream:
            for chunk in stream:
                if not chunk.choices:
                    continue
                delta = chunk.choices[0].delta
                if delta and delta.content:
                    yield delta.content
