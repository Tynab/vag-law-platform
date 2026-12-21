import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.api.v1.router import api_router
from app.core.config import settings
from app.core.database import engine

logging.basicConfig(
    level=settings.log_level.upper(),
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)
# Upload bodies larger than this are refused before they are read (multipart overhead included).
UPLOAD_BODY_LIMIT = settings.max_upload_size_bytes + 1024 * 1024


@asynccontextmanager
async def lifespan(_: FastAPI):
    try:
        yield
    finally:
        await engine.dispose()


docs_enabled = settings.environment != "production"
app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs" if docs_enabled else None,
    redoc_url="/redoc" if docs_enabled else None,
    openapi_url="/openapi.json" if docs_enabled else None,
)


@app.middleware("http")
async def limit_upload_body(request: Request, call_next):
    """Reject oversized uploads from the Content-Length header, before Starlette spools them."""
    if request.method == "POST" and request.url.path == f"{settings.api_v1_prefix}/documents":
        length = request.headers.get("content-length")
        if length is None:
            return JSONResponse(
                {"detail": "Thiếu Content-Length."}, status_code=status.HTTP_411_LENGTH_REQUIRED
            )
        if not length.isdigit() or int(length) > UPLOAD_BODY_LIMIT:
            return JSONResponse(
                {"detail": f"File vượt quá {settings.max_upload_size_mb} MB."},
                status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            )
    return await call_next(request)


if settings.allowed_cors_origins:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
app.include_router(api_router, prefix=settings.api_v1_prefix)


@app.get("/health", tags=["System"])
@app.get("/health/live", tags=["System"])
async def liveness() -> dict[str, str]:
    return {"status": "ok", "service": settings.app_name}


@app.get("/health/ready", tags=["System"])
async def readiness() -> dict[str, str]:
    try:
        async with engine.connect() as connection:
            await connection.execute(text("SELECT 1"))
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database is unavailable",
        ) from exc
    return {"status": "ready", "service": settings.app_name}
