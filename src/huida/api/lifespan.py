"""FastAPI lifespan：装配并释放仓储、检索、Agent 与外部客户端。"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.concurrency import run_in_threadpool

from huida.agent.biz_client import JavaBizClient
from huida.agent.nodes import AgentDependencies
from huida.agent.router import build_route_messages, parse_route_response
from huida.agent.service import AgentService
from huida.agent.synthesis import build_synthesis_messages
from huida.analytics.optimizer import KnowledgeOptimizer
from huida.api.state import _LlmSqlGeneratorAdapter, state
from huida.channels.base import CustomerServiceOrchestrator
from huida.config import get_settings
from huida.db.repository import DatabaseRepository
from huida.generation.chat import ChatService
from huida.ingestion.pipeline import IngestionPipeline
from huida.retrieval.engine import RetrievalEngine
from huida.text2sql.executor import ReadonlyPostgresRunner, Text2SQLExecutor

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings = get_settings()
    settings.validate_production()
    Path(settings.upload_dir).mkdir(parents=True, exist_ok=True)

    repo = DatabaseRepository(
        settings.database_url,
        pool_min_size=settings.db_pool_min_size,
        pool_max_size=settings.db_pool_max_size,
    )
    repo.open()
    repo.init_schema()
    stale_count = repo.fail_inflight_documents()
    if stale_count:
        logger.warning("Marked %d interrupted document(s) as failed after restart", stale_count)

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

    llm_provider = state.chat.llm_provider

    async def _route_fn(query: str, history_summary: str):
        """规则未命中时的轻量 LLM 路由兜底；任何异常都回落到确定性规则。"""
        try:
            raw = await run_in_threadpool(
                llm_provider.chat,
                messages=build_route_messages(query, history_summary),
                temperature=0.0,
                max_tokens=200,
            )
        except Exception as exc:
            logger.warning("Agent LLM route fallback unavailable: %s", exc.__class__.__name__)
            return None
        return parse_route_response(raw, query=query)

    async def _synthesize_stream(agent_state):
        """真实模型 Token 级流式合成；异常由 synthesize_node 回落到离线模板。"""
        async for token in llm_provider.async_stream_chat(
            messages=build_synthesis_messages(agent_state),
            temperature=0.2,
            max_tokens=1200,
        ):
            yield token
    state.agent = AgentService(
        deps=AgentDependencies(
            retrieval_engine=state.retrieval,
            text2sql_executor=state.text2sql,
            biz_client=state.biz_client,
            synthesize_stream_fn=_synthesize_stream,
            route_fn=_route_fn,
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
            llm_provider.aclose(),
        ):
            try:
                await close_coro
            except Exception:
                pass
        try:
            repo.close()
        except Exception:
            pass
