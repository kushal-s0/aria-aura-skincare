from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api import (
    routes_calls,
    routes_dashboard,
    routes_health,
    routes_orders,
    routes_settings,
    routes_stt,
    routes_tts,
    routes_workspace,
    ws_voice,
)
from app.core.config import get_settings
from app.core.database import init_db
from app.core.exceptions import AppError
from app.core.logging import get_logger, setup_logging
from app.core.security import client_key_from_request, rate_limiter

settings = get_settings()
setup_logging(settings.log_level)
logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    logger.info("Aria backend initialized", extra={"extra_fields": {"env": settings.app_env}})
    yield
    logger.info("Aria backend shutting down")


app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    description="Real-time multilingual AI voice customer support agent for Aura Skincare (strict ₹0 stack).",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "X-Workspace-Id", "X-Workspace-Token"],
)


@app.middleware("http")
async def rate_limit_middleware(request: Request, call_next):
    # Exempt health checks and CORS preflights
    if request.method == "OPTIONS" or request.url.path == "/health":
        return await call_next(request)

    key = client_key_from_request(request)
    allowed, retry_after = rate_limiter.check(key)
    if not allowed:
        return JSONResponse(
            status_code=429,
            content={"detail": f"Rate limit exceeded. Please wait {retry_after} seconds and try again."},
            headers={"Retry-After": str(retry_after)},
        )
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    return response


@app.exception_handler(AppError)
async def handle_app_error(_request: Request, exc: AppError):
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": exc.code, "detail": exc.detail},
    )


@app.exception_handler(Exception)
async def handle_unexpected_error(_request: Request, exc: Exception):
    logger.exception("Unhandled server exception")
    _ = exc
    return JSONResponse(
        status_code=500,
        content={"error": "INTERNAL_ERROR", "detail": "An unexpected server error occurred. Please try again."},
    )


app.include_router(routes_health.router)
app.include_router(routes_workspace.router)
app.include_router(routes_orders.router)
app.include_router(routes_settings.router)
app.include_router(routes_calls.router)
app.include_router(routes_dashboard.router)
app.include_router(routes_tts.router)
app.include_router(routes_stt.router)
app.include_router(ws_voice.router)
