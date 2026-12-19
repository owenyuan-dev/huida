"""FastAPI 主入口：装配中间件与各领域路由。"""

from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from prometheus_fastapi_instrumentator import Instrumentator

from huida.api.agent_router import build_agent_router
from huida.api.channels_router import build_channels_router
from huida.api.lifespan import lifespan
from huida.api.middleware import RequestContextMiddleware, build_error_envelope
from huida.api.routers.chat import build_chat_router
from huida.api.routers.contact import build_contact_router
from huida.api.routers.knowledge import build_knowledge_router
from huida.api.routers.ops import build_ops_router
from huida.api.state import state
from huida.config import get_settings


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="Huida（慧答）· 企业知识库与 AI 副驾驶引擎",
        version="0.2.0",
        description="基于混合检索（ParadeDB pgvector + 中文 BM25 + RRF）与交叉编码器重排序的企业知识库问答后端",
        lifespan=lifespan,
    )

    origins = [o.strip() for o in settings.cors_origins.split(",") if o.strip()]
    allow_origins = origins or ["*"]
    app.add_middleware(
        CORSMiddleware,
        allow_origins=allow_origins,
        allow_credentials=("*" not in allow_origins),
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.add_middleware(RequestContextMiddleware)

    @app.exception_handler(Exception)
    async def _unhandled_exception_handler(_request: Request, exc: Exception):
        import logging

        logging.getLogger("huida.api").exception("Unhandled FastAPI error: %s", exc.__class__.__name__)
        return build_error_envelope(
            status_code=500,
            code="INTERNAL_ERROR",
            message="服务内部异常，请稍后重试",
        )

    app.include_router(build_ops_router())
    app.include_router(build_knowledge_router())
    app.include_router(build_chat_router())
    app.include_router(build_contact_router())
    app.include_router(build_channels_router(lambda: state.cs_orchestrator))
    app.include_router(build_agent_router(lambda: state.agent))

    Instrumentator(
        should_group_status_codes=True,
        should_ignore_untemplated=True,
        excluded_handlers=["/metrics", "/openapi.json", "/docs", "/redoc"],
    ).instrument(app).expose(app, endpoint="/metrics", include_in_schema=False)
    return app


app = create_app()
