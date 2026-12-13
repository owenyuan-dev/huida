"""云端大模型抽象层（Model-Agnostic Provider），屏蔽厂商差异。"""

from huida.providers.embedding import EmbeddingProvider
from huida.providers.llm import LLMProvider
from huida.providers.ocr import OCRProvider
from huida.providers.reranker import RerankProvider

__all__ = ["EmbeddingProvider", "LLMProvider", "OCRProvider", "RerankProvider"]
