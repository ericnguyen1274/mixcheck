"""FastAPI application factory. Run with: uvicorn app.main:create_app --factory"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.errors import register_error_handlers
from app.api.middleware import BodyLimitMiddleware, RequestContextMiddleware
from app.api.v1 import analyses, auth, comparisons, health, lyrics, tracks, users, youtube
from app.core.config import Settings, get_settings
from app.core.database import build_engine, build_session_factory
from app.core.logging import configure_logging
from app.core.ratelimit import RateLimiter
from app.utils.storage import LocalStorage


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings.log_level)
    engine = build_engine(settings)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        yield
        engine.dispose()

    app = FastAPI(
        title="MixCheck API",
        version="1.0.0",
        description="Audio measurements and estimates. It does not judge mix quality.",
        lifespan=lifespan,
    )
    app.state.settings = settings
    app.state.session_factory = build_session_factory(engine)
    app.state.storage = LocalStorage(settings.storage_dir)
    app.state.auth_limiter = RateLimiter(settings.auth_attempts_per_minute)
    app.state.external_limiter = RateLimiter(settings.external_calls_per_minute)

    register_error_handlers(app)
    app.add_middleware(
        BodyLimitMiddleware,
        default_limit=64 * 1024,
        upload_path="/api/v1/tracks",
        upload_limit=settings.max_upload_bytes,
    )
    app.add_middleware(RequestContextMiddleware)
    # Added last, so it is outermost and error responses also get CORS headers.
    if settings.cors_origin_list:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=settings.cors_origin_list,
            allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
            allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
            expose_headers=["X-Request-ID"],
        )

    api = APIRouter(prefix="/api/v1")
    for module in (health, auth, users, tracks, analyses, comparisons, lyrics, youtube):
        api.include_router(module.router)
    app.include_router(api)
    return app
