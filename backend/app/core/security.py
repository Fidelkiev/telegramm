"""
Аутентификация (JWT) и tenant-контекст для PostgreSQL Row Level Security
"""

from uuid import UUID

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import text

from app.core.config import settings
from app.db.session import AsyncSessionLocal

bearer_scheme = HTTPBearer(auto_error=False)


def create_access_token(tenant_id, user_id=None) -> str:
    """Создать JWT access-токен с tenant_id в payload"""
    payload = {
        "tenant_id": str(tenant_id),
        "type": "access",
    }
    if user_id:
        payload["sub"] = str(user_id)
    return jwt.encode(payload, settings.SECRET_KEY, algorithm="HS256")


def decode_access_token(token: str) -> dict:
    """Декодировать и проверить подпись JWT"""
    return jwt.decode(token, settings.SECRET_KEY, algorithms=["HS256"])


async def get_current_tenant_id(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
) -> UUID:
    """Зависимость: извлекает tenant_id из JWT (Authorization: Bearer ...)"""
    if not credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
        )

    try:
        payload = decode_access_token(credentials.credentials)
    except jwt.PyJWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
        )

    tenant_id = payload.get("tenant_id")
    if not tenant_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token missing tenant_id",
        )

    try:
        return UUID(str(tenant_id))
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid tenant_id in token",
        )


async def get_tenant_db(
    tenant_id: UUID = Depends(get_current_tenant_id),
):
    """
    Зависимость: сессия БД с tenant-контекстом для RLS.
    Выполняет SET LOCAL app.current_tenant для текущей транзакции.
    """
    async with AsyncSessionLocal() as session:
        await session.execute(
            text("SELECT set_config('app.current_tenant', :tenant_id, true)"),
            {"tenant_id": str(tenant_id)},
        )
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()
