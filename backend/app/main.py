"""
TNC 2.0 - Telegram Nexus Core
Главный entry point FastAPI приложения
"""

import logging
from contextlib import asynccontextmanager

import structlog
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import api_router
from app.core.config import settings
from app.core.logging import configure_logging
from app.db.session import engine

logger = structlog.get_logger()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifespan контекст для инициализации и shutdown"""
    # Startup
    configure_logging()
    logger.info("tnc.startup", version="2.0.0", env=settings.ENV)

    yield

    # Shutdown
    logger.info("tnc.shutdown", message="Graceful shutdown initiated")
    await engine.dispose()
    logger.info("tnc.shutdown_complete")


app = FastAPI(
    title="Telegram Nexus Core 2.0",
    description="Мультитенантная SaaS-платформа управления Telegram-ботами с ИИ-ядром",
    version="2.0.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# API роуты
app.include_router(api_router, prefix="/api/v1")


@app.get("/health")
async def health_check():
    """Health check endpoint для k8s/балансировщиков"""
    return {"status": "healthy", "version": "2.0.0"}


@app.get("/ready")
async def readiness_check():
    """Readiness probe - проверка подключения к PostgreSQL и Redis"""
    from fastapi.responses import JSONResponse
    from sqlalchemy import text

    from app.db.session import AsyncSessionLocal
    from app.services.redis_service import redis_service

    result = {"status": "ready", "database": "ok", "redis": "ok"}

    # Проверка PostgreSQL
    try:
        async with AsyncSessionLocal() as session:
            await session.execute(text("SELECT 1"))
    except Exception:
        result["database"] = "error"

    # Проверка Redis
    try:
        await redis_service.connect()
        await redis_service.client.ping()
    except Exception:
        result["redis"] = "error"

    if result["database"] == "error" or result["redis"] == "error":
        result["status"] = "not_ready"
        return JSONResponse(status_code=503, content=result)

    return result
