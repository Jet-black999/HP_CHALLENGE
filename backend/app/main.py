import logging
from contextlib import asynccontextmanager
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from starlette.exceptions import HTTPException

from app.agent.tools import InventoryToolExecutor
from app.agent.workflow import OllamaAdapter
from app.api.chat import router as chat_router
from app.api.evaluations import router as evaluations_router
from app.api.inventory import router
from app.api.metrics import router as metrics_router
from app.api.telemetry import router as telemetry_router
from app.core.config import Settings
from app.core.errors import ChatError, UnknownModelError
from app.db.session import build_engine
from app.services.chat import ChatService
from app.services.knowledge import KnowledgeService, OllamaEmbedder
from app.services.telemetry import SQLTelemetry

logger = logging.getLogger(__name__)


def create_app(
    settings: Settings | None = None,
    *,
    model_adapter=None,
    tool_executor=None,
    telemetry_sink=None,
    knowledge_service=None,
) -> FastAPI:
    settings = settings or Settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.engine = build_engine(settings.database_url.get_secret_value())
        adapter = model_adapter if model_adapter is not None else OllamaAdapter(settings)
        executor = (
            tool_executor if tool_executor is not None else InventoryToolExecutor(app.state.engine)
        )
        # Dedicated short transaction and timeout, isolated from inventory reads.
        telemetry_engine = build_engine(
            settings.database_url.get_secret_value(), statement_timeout_ms=1000
        )
        app.state.telemetry_sink = (
            telemetry_sink if telemetry_sink is not None else SQLTelemetry(telemetry_engine)
        )
        embedder = None
        knowledge = knowledge_service
        if settings.rag_enabled and knowledge is None:
            embedder = OllamaEmbedder(
                settings.ollama_base_url, settings.embedding_model, timeout=25
            )
            knowledge = KnowledgeService(app.state.engine, embedder, settings.rag_top_k)
        app.state.chat_service = ChatService(
            settings, adapter, executor, app.state.telemetry_sink, knowledge
        )
        try:
            yield
        finally:
            await adapter.close()
            if embedder is not None:
                await embedder.close()
            app.state.engine.dispose()
            telemetry_engine.dispose()

    app = FastAPI(
        title="GPU Assistant API",
        description="Read-only access to a simulated GPU inventory. No real cluster monitoring.",
        version="0.1.0",
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type", "X-Request-ID"],
        expose_headers=["X-Request-ID"],
    )

    @app.middleware("http")
    async def request_id(request: Request, call_next):
        request.state.request_id = str(uuid4())
        response = await call_next(request)
        response.headers["X-Request-ID"] = request.state.request_id
        return response

    def error(request: Request, code: str, message: str, status: int) -> JSONResponse:
        request_id = getattr(request.state, "request_id", str(uuid4()))
        return JSONResponse(
            status_code=status,
            content={"error": {"code": code, "message": message, "request_id": request_id}},
            headers={"X-Request-ID": request_id},
        )

    @app.exception_handler(ChatError)
    async def chat_error(request: Request, exc: ChatError):
        response = error(request, exc.code, exc.message, exc.status_code)
        if exc.retry_after is not None:
            response.headers["Retry-After"] = str(exc.retry_after)
        import json

        content = json.loads(response.body)
        for field in ("session_id", "run_id"):
            if value := getattr(exc, field, None):
                content[field] = str(value)
        return JSONResponse(
            content=content,
            status_code=exc.status_code,
            headers={k: v for k, v in response.headers.items() if k != "content-length"},
        )

    @app.exception_handler(UnknownModelError)
    async def unknown_model(request: Request, exc: UnknownModelError):
        return error(
            request, "unknown_model", "The requested GPU model is not in the inventory.", 404
        )

    @app.exception_handler(RequestValidationError)
    async def invalid_request(request: Request, exc: RequestValidationError):
        return error(request, "invalid_request", "Request parameters failed validation.", 422)

    @app.exception_handler(SQLAlchemyError)
    async def database_error(request: Request, exc: SQLAlchemyError):
        logger.warning("Database operation failed request_id=%s", request.state.request_id)
        return error(request, "database_unavailable", "The inventory database is unavailable.", 503)

    @app.exception_handler(HTTPException)
    async def http_error(request: Request, exc: HTTPException):
        return error(request, "http_error", str(exc.detail), exc.status_code)

    @app.exception_handler(Exception)
    async def unexpected_error(request: Request, exc: Exception):
        logger.error("Unexpected failure request_id=%s", getattr(request.state, "request_id", ""))
        return error(request, "internal_error", "An unexpected error occurred.", 500)

    @app.get("/health", tags=["Health"])
    def health():
        return {"status": "ok"}

    @app.get("/ready", tags=["Health"])
    def ready(request: Request):
        with request.app.state.engine.connect() as connection:
            connection.execute(text("SELECT 1 FROM gpu_models LIMIT 1"))
            connection.execute(text("SELECT 1 FROM gpu_devices LIMIT 1"))
            version = connection.scalar(
                text("SELECT extversion FROM pg_extension WHERE extname='vector'")
            )
            if not version:
                return error(request, "database_not_ready", "The vector extension is missing.", 503)
        return {"status": "ready", "database": "ready", "llm": "checked_on_chat_request"}

    app.include_router(router)
    app.include_router(chat_router)
    app.include_router(telemetry_router)
    app.include_router(metrics_router)
    app.include_router(evaluations_router)
    return app


app = create_app()
