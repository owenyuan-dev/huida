"""FastAPI lifespan：装配并释放仓储、检索、Agent 与外部客户端。"""

from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI

from huida.agent.biz_client import JavaBizClient
from huida.agent.nodes import AgentDependencies
from huida.agent.service import AgentService
from huida.analytics.optimizer import KnowledgeOptimizer
from huida.api.state import _LlmSqlGeneratorAdapter, state
from huida.channels.base import CustomerServiceOrchestrator
from huida.config import get_settings
from huida.db.repository import DatabaseRepository
from huida.generation.chat import ChatService
from huida.ingestion.pipeline import IngestionPipeline
from huida.retrieval.engine import RetrievalEngine
from huida.text2sql.executor import ReadonlyPostgresRunner, Text2SQLExecutor


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings = get_settings()
    settings.validate_production()
    Path(settings.upload_dir).mkdir(parents=True, exist_ok=True)

    repo = DatabaseRepository(settings.database_url)
    repo.open()
    repo.init_schema()

    state.repo = repo
    state.ingestion = IngestionPipeline(settings=settings, repo=repo)
    state.retrieval = RetrievalEngine(settings=settings, repo=repo)
    state.chat = ChatService(settings=settings, repo=repo, retrieval_engine=state.retrieval)
    state.cs_orchestrator = CustomerServiceOrchestrator(chat_service=state.chat)
    state.optimizer = KnowledgeOptimizer(
        settings=settings,
        repo=repo,
        retrieval_engine=state.retrieval,
        embedding_provider=state.retrieval.embedding_provider,
        llm_provider=state.chat.llm_provider,
    )
    state.biz_client = JavaBizClient(
        base_url=settings.java_biz_base_url,
        internal_token=settings.internal_api_token,
    )
    state.readonly_runner = ReadonlyPostgresRunner(settings.readonly_database_url)
    state.text2sql = Text2SQLExecutor(
        settings=settings,
        generator=_LlmSqlGeneratorAdapter(state.chat.llm_provider),
        runner=state.readonly_runner,
    )
    state.agent = AgentService(
        deps=AgentDependencies(
            retrieval_engine=state.retrieval,
            text2sql_executor=state.text2sql,
            biz_client=state.biz_client,
            max_context_chars=settings.max_context_chars,
        ),
        database_url=settings.database_url,
    )
    await state.agent.open()
    try:
        yield
    finally:
        for close_coro in (
            state.agent.close(),
            state.readonly_runner.close(),
            state.biz_client.aclose(),
        ):
            try:
                await close_coro
            except Exception:
                pass
        try:
            repo.close()
        except Exception:
            pass
