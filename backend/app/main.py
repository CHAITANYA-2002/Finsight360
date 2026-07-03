"""FinSight 360 API entrypoint."""

import logging
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app import __version__
from app.core.config import get_settings
from app.core.database import init_db
from app.core.logging import configure_logging
from app.core.rate_limit import build_limiter
from app.services.event_wiring import wire_events

logger = logging.getLogger("finsight")


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(json_logs=settings.is_production)

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        init_db()
        wire_events()
        if settings.seed_on_startup:
            from app.seed.demo import seed_demo

            seed_demo()
        logger.info("%s v%s started (env=%s)", settings.app_name, __version__, settings.environment)
        yield

    app = FastAPI(
        title="FinSight 360 API",
        version=__version__,
        description="AI-powered financial operating system for individuals, freelancers, and small businesses.",
        docs_url="/docs",
        openapi_url="/openapi.json",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    limiter = build_limiter()

    @app.middleware("http")
    async def security_and_rate_limit(request: Request, call_next):
        return await _security_middleware(request, call_next, limiter, settings)

    from app.api.v1 import auth, goals, invoices, investments, loans, platform, transactions

    prefix = "/api/v1"
    app.include_router(auth.router, prefix=prefix)
    app.include_router(transactions.router, prefix=prefix)
    app.include_router(transactions.budget_router, prefix=prefix)
    app.include_router(invoices.router, prefix=prefix)
    app.include_router(invoices.client_router, prefix=prefix)
    app.include_router(loans.router, prefix=prefix)
    app.include_router(investments.router, prefix=prefix)
    app.include_router(goals.router, prefix=prefix)
    app.include_router(platform.router, prefix=prefix)

    @app.get("/healthz", tags=["ops"])
    def healthz():
        return {"status": "ok", "version": __version__}

    return app


async def _security_middleware(request: Request, call_next, limiter, settings):
    # rate limit by client IP + path bucket (auth endpoints get their own bucket)
    client_ip = request.client.host if request.client else "unknown"
    bucket = "auth" if request.url.path.startswith("/api/v1/auth") else "api"
    if not limiter.hit(f"{client_ip}:{bucket}", settings.rate_limit_requests, settings.rate_limit_window_seconds):
        return JSONResponse(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            content={"detail": "Rate limit exceeded. Try again shortly."},
        )

    start = time.perf_counter()
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    if settings.is_production:
        response.headers["Strict-Transport-Security"] = "max-age=63072000; includeSubDomains"
    response.headers["X-Response-Time-Ms"] = f"{(time.perf_counter() - start) * 1000:.1f}"
    return response


app = create_app()
