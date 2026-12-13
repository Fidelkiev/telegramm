"""
Health check endpoints
"""

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db

router = APIRouter()


@router.get("/")
async def health():
    """Базовый health check"""
    return {"status": "ok", "service": "tnc-api"}


@router.get("/db")
async def health_db(db: AsyncSession = Depends(get_db)):
    """Проверка подключения к БД"""
    try:
        # Простой пинг БД
        from sqlalchemy import text
        result = await db.execute(text("SELECT 1"))
        return {"status": "ok", "database": "connected"}
    except Exception as e:
        return {"status": "error", "database": str(e)}
