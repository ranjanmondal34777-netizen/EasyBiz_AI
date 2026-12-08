import asyncio
import sys
from typing import Any, Dict

from fastapi import Depends, FastAPI, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.middleware.gzip import GZipMiddleware

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

from app.api.v1.router import api_v1_router
from app.config.settings import get_settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import configure_logging
from app.core.middleware import RequestIDMiddleware, SecurityHeadersMiddleware
from app.core.rate_limit import rate_limiter
from app.database.session import get_db

settings = get_settings()
configure_logging(settings.LOG_LEVEL)

app = FastAPI(
    title=settings.APP_NAME,
    version="1.0.0",
    description="EasyBiz AI — Multi-tenant AI-powered small-business management platform",
)

# Middleware executes outer-to-inner; add GZip, RequestID, SecurityHeaders, then CORS
app.add_middleware(GZipMiddleware, minimum_size=500)
app.add_middleware(RequestIDMiddleware)
app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=[
        "Authorization",
        "Content-Type",
        "X-Business-ID",
        "X-Request-ID",
    ],
    expose_headers=["X-Request-ID"],
)

register_exception_handlers(app)
app.include_router(api_v1_router)


@app.get("/health", tags=["Health"])
@app.get("/api/health", tags=["Health"])
@app.get("/api/v1/health", tags=["Health"])
async def health_check() -> Dict[str, str]:
    return {"status": "ok", "service": settings.APP_NAME}


@app.get("/health/live", tags=["Health"])
async def liveness_probe() -> Dict[str, str]:
    return {"status": "alive", "service": settings.APP_NAME}


@app.get("/health/ready", tags=["Health"])
async def readiness_probe(
    db: AsyncSession = Depends(get_db),
) -> JSONResponse:
    db_ok = False
    try:
        await db.execute(text("SELECT 1"))
        db_ok = True
    except Exception:
        db_ok = False

    active_settings = get_settings()
    redis_configured = bool(active_settings.REDIS_URL.strip())
    redis_ok, redis_detail = await rate_limiter.ping_redis()

    if not redis_configured:
        redis_state = "not_configured"
        overall_status = "ok"
    elif redis_ok:
        redis_state = "ok"
        overall_status = "ok"
    else:
        redis_state = f"degraded ({redis_detail})"
        overall_status = "degraded"

    if not db_ok:
        payload: Dict[str, Any] = {
            "status": "unready",
            "service": settings.APP_NAME,
            "dependencies": {
                "database": "unavailable",
                "redis": redis_state,
            },
        }
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE, content=payload
        )

    return JSONResponse(
        status_code=status.HTTP_200_OK,
        content={
            "status": overall_status,
            "service": settings.APP_NAME,
            "dependencies": {
                "database": "ok",
                "redis": redis_state,
            },
        },
    )
