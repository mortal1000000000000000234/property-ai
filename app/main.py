from contextlib import asynccontextmanager
from time import perf_counter
from uuid import uuid4

import httpx
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app import logs
from app.api import router
from app.boss import router as boss_router
from app.config import ROOT, Settings
from app.graph import build_check_graph
from app.integrations.base import PlatformError
from app.integrations.platform_client import PlatformClient
from app.intent.graph import build_intent_graph
from app.llm import DeepSeek, ModelError


def create_app(
    settings: Settings | None = None,
    *,
    transport: httpx.AsyncBaseTransport | None = None,
    platform_transport: httpx.AsyncBaseTransport | None = None,
) -> FastAPI:
    settings = settings or Settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        logs.configure(settings)
        try:
            async with (
                httpx.AsyncClient(
                    timeout=settings.model_timeout_seconds,
                    transport=transport,
                    follow_redirects=False,
                ) as client,
                httpx.AsyncClient(
                    base_url=str(settings.platform_base_url),
                    timeout=settings.platform_timeout_seconds,
                    transport=platform_transport,
                    follow_redirects=False,
                    trust_env=False,
                ) as platform_http,
            ):
                app.state.platform = PlatformClient(platform_http)
                app.state.settings = settings
                model = DeepSeek(settings, client)
                app.state.check_graph = build_check_graph(model)
                app.state.intent_graph = build_intent_graph(model, app.state.platform)
                logs.logger.info("service_started", extra={"model": settings.deepseek_model})
                yield
        finally:
            logs.logger.info("service_stopped")
            logs.close_handlers()

    app = FastAPI(title="园区 AI · 基础服务", version="0.1.0", lifespan=lifespan)
    app.add_middleware(
        TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "testserver"]
    )

    @app.middleware("http")
    async def access_log(request: Request, call_next):
        request.state.request_id = uuid4().hex
        start = perf_counter()
        try:
            response = await call_next(request)
        except Exception:
            logs.logger.error("internal_error", extra={"request_id": request.state.request_id})
            response = JSONResponse(
                {"code": "internal_error", "request_id": request.state.request_id}, status_code=500
            )
        response.headers["X-Request-ID"] = request.state.request_id
        logs.logger.info(
            "request_finished",
            extra={
                "method": request.method,
                "route": getattr(request.scope.get("route"), "path", "unknown"),
                "status": response.status_code,
                "request_id": request.state.request_id,
                "elapsed_ms": round((perf_counter() - start) * 1000),
            },
        )
        return response

    @app.exception_handler(ModelError)
    async def model_error(request: Request, exc: ModelError):
        data = {"code": exc.code, "request_id": request.state.request_id}
        logs.logger.warning("model_failed", extra=data)
        return JSONResponse(data, status_code=exc.status)

    @app.exception_handler(PlatformError)
    async def platform_error(request: Request, exc: PlatformError):
        data = {"code": exc.code, "request_id": request.state.request_id}
        logs.logger.warning("platform_failed", extra=data)
        return JSONResponse(data, status_code=exc.status)

    web_dir = ROOT / "frontend" / "dist"
    has_frontend = (web_dir / "index.html").is_file()
    if has_frontend:
        app.mount("/ui", StaticFiles(directory=web_dir, html=True), name="ui")

    @app.get("/", include_in_schema=False)
    async def home():
        return RedirectResponse("/ui/" if has_frontend else "/docs")

    app.include_router(router)
    app.include_router(boss_router)
    return app


app = create_app()
