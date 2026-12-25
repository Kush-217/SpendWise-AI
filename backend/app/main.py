"""SpendWise AI FastAPI application entrypoint."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import get_settings
from app.database import init_db
from app.routers import analytics, assistant, auth, budgets, imports, reports, subscriptions, transactions
from app.security import get_client_ip, rate_limiter

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("spendwise")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings = get_settings()
    settings.ensure_local_dirs()
    init_db()
    logger.info("SpendWise AI backend ready (env=%s, gemini=%s)", settings.app_env, settings.is_gemini_configured)
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        description="AI-powered personal expense tracking, bank CSV import, subscription detection, and financial analytics API.",
        version="1.0.0",
        lifespan=lifespan,
        docs_url="/api/docs" if settings.app_env != "production" else None,
        redoc_url="/api/redoc" if settings.app_env != "production" else None,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "Accept"],
        expose_headers=["Content-Disposition"],
    )

    @app.middleware("http")
    async def security_and_rate_limit_middleware(request: Request, call_next):
        path = request.url.path
        if path.startswith(settings.api_prefix) and not path.endswith("/health"):
            ip = get_client_ip(request)
            allowed, retry_after = rate_limiter.check(
                f"api:{ip}", limit=settings.rate_limit_api_per_min
            )
            if not allowed:
                return JSONResponse(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    content={"detail": "Rate limit exceeded. Please slow down and try again."},
                    headers={"Retry-After": str(retry_after)},
                )

        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["X-XSS-Protection"] = "0"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        if path.startswith(settings.api_prefix):
            response.headers["Content-Security-Policy"] = "default-src 'none'; frame-ancestors 'none'"
        if settings.app_env.lower() == "production":
            response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        return response

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(_request: Request, exc: RequestValidationError):
        friendly = []
        for err in exc.errors():
            loc = ".".join(str(p) for p in err.get("loc", []) if p not in ("body",))
            msg = err.get("msg", "Invalid value.")
            friendly.append(f"{loc}: {msg}" if loc else msg)
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            content={"detail": "; ".join(friendly) or "Invalid request payload."},
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(_request: Request, exc: Exception):
        logger.exception("Unhandled server error: %s", type(exc).__name__)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"detail": "An unexpected server error occurred. Please try again."},
        )

    @app.get(f"{settings.api_prefix}/health", tags=["Health"])
    def health_check():
        return {
            "status": "ok",
            "app": settings.app_name,
            "version": "1.0.0",
            "gemini_configured": settings.is_gemini_configured,
        }

    prefix = settings.api_prefix
    app.include_router(auth.router, prefix=prefix)
    app.include_router(transactions.router, prefix=prefix)
    app.include_router(imports.router, prefix=prefix)
    app.include_router(subscriptions.router, prefix=prefix)
    app.include_router(analytics.router, prefix=prefix)
    app.include_router(budgets.router, prefix=prefix)
    app.include_router(assistant.router, prefix=prefix)
    app.include_router(reports.router, prefix=prefix)

    return app


app = create_app()
