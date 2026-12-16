"""应用级共享状态与 LLM→SQL 适配器。"""

from __future__ import annotations

from typing import Any

from fastapi.concurrency import run_in_threadpool

from huida.agent.biz_client import JavaBizClient
from huida.agent.service import AgentService
from huida.analytics.optimizer import KnowledgeOptimizer
from huida.channels.base import CustomerServiceOrchestrator
from huida.db.repository import DatabaseRepository
from huida.generation.chat import ChatService
from huida.ingestion.pipeline import IngestionPipeline
from huida.retrieval.engine import RetrievalEngine
from huida.text2sql.executor import ReadonlyPostgresRunner, Text2SQLExecutor


class _LlmSqlGeneratorAdapter:
    """将同步 LLMProvider 包装为异步 SqlGeneratorProtocol（经线程池调用，零阻塞事件循环）。"""

    def __init__(self, llm_provider: Any) -> None:
        self._llm = llm_provider

    async def generate_sql(self, messages: list[dict[str, str]]) -> str:
        return await run_in_threadpool(self._llm.chat, messages=messages)


class AppState:
    repo: DatabaseRepository
    ingestion: IngestionPipeline
    retrieval: RetrievalEngine
    chat: ChatService
    cs_orchestrator: CustomerServiceOrchestrator
    optimizer: KnowledgeOptimizer
    biz_client: JavaBizClient
    readonly_runner: ReadonlyPostgresRunner
    text2sql: Text2SQLExecutor
    agent: AgentService


state = AppState()
