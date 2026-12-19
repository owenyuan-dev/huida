"""统一向量嵌入客户端（百炼 text-embedding-v4 / 智谱 embedding-3，统一 1024 维）。"""

from __future__ import annotations

from openai import OpenAI

from huida.config import ProviderName, Settings
from huida.providers.retry import retry_on_transient
from huida.providers.stub import stub_embedding


class EmbeddingProvider:
    """支持批量切分与统一维度输出的 Embedding 封装。"""

    def __init__(self, settings: Settings, provider: ProviderName | None = None) -> None:
        self.settings = settings
        api_key, base_url, model = settings.get_embedding_config(provider)
        self.model = model
        self.dimensions = settings.embedding_dimensions
        self._stub = settings.resolve_provider(provider or settings.embedding_provider, "embedding") == "stub"
        self._client = (
            None
            if self._stub
            else OpenAI(api_key=api_key or "missing-key", base_url=base_url, timeout=60.0)
        )

    def embed_texts(self, texts: list[str], batch_size: int = 10, *, deduplicate: bool = True) -> list[list[float]]:
        """批量向量化，默认每批 10 条（兼容百炼 text-embedding-v4 批大小限制，并自动对重复文本去重省费）。"""
        if not texts:
            return []

        normalized = [t[:6000] if t.strip() else " " for t in texts]
        if self._stub:
            return [stub_embedding(text, self.dimensions) for text in normalized]

        unique_texts = list(dict.fromkeys(normalized)) if (deduplicate and len(normalized) > 1) else normalized

        unique_vectors: list[list[float]] = []
        for start in range(0, len(unique_texts), batch_size):
            batch = unique_texts[start : start + batch_size]
            resp = retry_on_transient(
                lambda b=batch: self._client.embeddings.create(
                    model=self.model,
                    input=b,
                    dimensions=self.dimensions,
                ),
                op_name="embedding",
            )
            sorted_data = sorted(resp.data, key=lambda item: item.index)
            unique_vectors.extend([item.embedding for item in sorted_data])

        if len(unique_texts) == len(normalized):
            return unique_vectors
        vec_map = dict(zip(unique_texts, unique_vectors, strict=True))
        return [vec_map[t] for t in normalized]

    def embed_query(self, query: str) -> list[float]:
        return self.embed_texts([query], batch_size=1)[0]
