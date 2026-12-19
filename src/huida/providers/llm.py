"""OpenAI 兼容大语言模型客户端（支持百炼 DeepSeek-V3 / DeepSeek 官方 / 智谱 GLM）。"""

from __future__ import annotations

import asyncio
import logging
import random
from collections.abc import AsyncIterator, Iterator
from typing import Any

from openai import AsyncOpenAI, OpenAI

from huida.config import ProviderName, Settings
from huida.providers.retry import is_retryable, retry_on_transient
from huida.providers.stub import stub_chat_answer, stub_stream_tokens

logger = logging.getLogger(__name__)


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
        capability = "judge" if for_judge else "llm"
        self.provider = settings.resolve_provider(
            provider or (settings.judge_provider if for_judge else settings.llm_provider),
            capability,
        )
        api_key, base_url, model = settings.get_llm_config(provider, for_judge=for_judge)
        self.model = model
        self.base_url = base_url
        self._api_key = api_key or "missing-key"
        self._stub = self.provider == "stub"
        self._client = (
            None
            if self._stub
            else OpenAI(api_key=self._api_key, base_url=base_url, timeout=120.0)
        )
        self._async_client: AsyncOpenAI | None = None

    def chat(
        self,
        messages: list[dict[str, Any]],
        temperature: float = 0.1,
        max_tokens: int = 4096,
    ) -> str:
        if self._stub:
            return stub_chat_answer(messages)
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
        if self._stub:
            yield from stub_stream_tokens(stub_chat_answer(messages))
            return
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

    def _get_async_client(self) -> AsyncOpenAI:
        if self._async_client is None:
            self._async_client = AsyncOpenAI(
                api_key=self._api_key,
                base_url=self.base_url,
                timeout=120.0,
            )
        return self._async_client

    async def async_stream_chat(
        self,
        messages: list[dict[str, Any]],
        temperature: float = 0.1,
        max_tokens: int = 4096,
    ) -> AsyncIterator[str]:
        """真正的异步 Token 级流式生成：不占用事件循环线程，逐 token yield。"""
        if self._stub:
            for token in stub_stream_tokens(stub_chat_answer(messages)):
                yield token
            return
        client = self._get_async_client()
        last_exc: Exception | None = None
        stream = None
        for attempt in range(1, 4):
            try:
                stream = await client.chat.completions.create(
                    model=self.model,
                    messages=messages,
                    temperature=temperature,
                    max_tokens=max_tokens,
                    stream=True,
                )
                break
            except Exception as exc:
                last_exc = exc
                if attempt >= 3 or not is_retryable(exc):
                    raise
                delay = 0.6 * (2 ** (attempt - 1)) + random.uniform(0.0, 0.25)
                logger.warning(
                    "llm_async_stream_chat failed (attempt %d/3): %s; retrying in %.2fs",
                    attempt,
                    exc,
                    delay,
                )
                await asyncio.sleep(delay)
        if stream is None:
            assert last_exc is not None
            raise last_exc
        async with stream:
            async for chunk in stream:
                if not chunk.choices:
                    continue
                delta = chunk.choices[0].delta
                if delta and delta.content:
                    yield delta.content

    async def aclose(self) -> None:
        """释放异步 HTTP 连接池（生命周期结束时调用）。"""
        if self._async_client is not None:
            await self._async_client.close()
            self._async_client = None
