"""云端交叉编码器重排序客户端（支持阿里云百炼 qwen3-rerank 与智谱 rerank）。"""

from __future__ import annotations

from dataclasses import dataclass

import httpx

from huida.config import ProviderName, Settings
from huida.providers.retry import retry_on_transient
from huida.providers.stub import stub_rerank


@dataclass
class RerankItem:
    index: int
    relevance_score: float


class RerankProvider:
    """统一 Rerank API 适配器，屏蔽百炼与智谱响应字段差异。"""

    def __init__(self, settings: Settings, provider: ProviderName | None = None) -> None:
        self.settings = settings
        api_key, url, model, resolved = settings.get_rerank_config(provider)
        self.api_key = api_key
        self.url = url
        self.model = model
        self.resolved_provider = resolved
        self._stub = resolved == "stub"
        self._http = None if self._stub else httpx.Client(timeout=60.0)

    def rerank(
        self,
        query: str,
        documents: list[str],
        top_n: int = 5,
    ) -> list[RerankItem]:
        if not documents:
            return []
        if self._stub:
            return [
                RerankItem(index=item.index, relevance_score=item.relevance_score)
                for item in stub_rerank(query, documents, top_n=top_n)
            ]

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": self.model,
            "query": query,
            "documents": [doc[:3500] for doc in documents],
            "top_n": min(top_n, len(documents)),
        }

        def _post() -> dict:
            resp = self._http.post(self.url, headers=headers, json=payload)
            resp.raise_for_status()
            return resp.json()

        data = retry_on_transient(_post, op_name="rerank")

        # 兼容百炼 compatible-api/v1/reranks（results）与原生/智谱返回结构
        raw_results = (
            data.get("results")
            or data.get("output", {}).get("results")
            or data.get("data")
            or []
        )
        items: list[RerankItem] = []
        for entry in raw_results:
            idx = int(entry["index"])
            score = float(entry.get("relevance_score", entry.get("score", 0.0)))
            items.append(RerankItem(index=idx, relevance_score=score))

        items.sort(key=lambda x: x.relevance_score, reverse=True)
        return items
