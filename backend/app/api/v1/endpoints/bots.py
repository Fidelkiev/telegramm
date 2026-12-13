"""
API endpoints для управления ботами
"""

from typing import List
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.services.bot_service import bot_service

router = APIRouter()


class BotCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    telegram_token: str = Field(..., min_length=10)


class BotUpdateRequest(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    status: Optional[str] = Field(None, pattern="^(active|paused)$")


class BotResponse(BaseModel):
    id: UUID
    name: str
    status: str
    webhook_url: Optional[str]
    created_at: str


class BotDetailResponse(BotResponse):
    # Токен не возвращается для безопасности
    settings: dict


@router.post("/", response_model=BotResponse, status_code=status.HTTP_201_CREATED)
async def create_bot(
    request: BotCreateRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    Создание нового Telegram бота
    - Проверяет токен через Telegram API
    - Шифрует токен перед сохранением
    - Устанавливает webhook
    """
    # TODO: Получить tenant_id из контекста аутентификации
    tenant_id = UUID("11111111-1111-1111-1111-111111111111")  # Заглушка

    try:
        bot = await bot_service.create_bot(
            db=db,
            tenant_id=tenant_id,
            name=request.name,
            telegram_token=request.telegram_token
        )

        return BotResponse(
            id=bot.id,
            name=bot.name,
            status=bot.status,
            webhook_url=bot.webhook_url,
            created_at=bot.created_at.isoformat()
        )
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )


@router.get("/", response_model=List[BotResponse])
async def list_bots(
    db: AsyncSession = Depends(get_db)
):
    """Список ботов текущего tenant"""
    # TODO: Получить tenant_id из контекста аутентификации
    tenant_id = UUID("11111111-1111-1111-1111-111111111111")  # Заглушка

    bots = await bot_service.list_bots(db, tenant_id)

    return [
        BotResponse(
            id=bot.id,
            name=bot.name,
            status=bot.status,
            webhook_url=bot.webhook_url,
            created_at=bot.created_at.isoformat()
        )
        for bot in bots
    ]


@router.get("/{bot_id}", response_model=BotDetailResponse)
async def get_bot(
    bot_id: UUID,
    db: AsyncSession = Depends(get_db)
):
    """Получение деталей бота"""
    from app.db.models import Bot

    bot = await db.get(Bot, bot_id)
    if not bot:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Bot not found"
        )

    return BotDetailResponse(
        id=bot.id,
        name=bot.name,
        status=bot.status,
        webhook_url=bot.webhook_url,
        created_at=bot.created_at.isoformat(),
        settings=bot.settings or {}
    )


@router.patch("/{bot_id}", response_model=BotResponse)
async def update_bot(
    bot_id: UUID,
    request: BotUpdateRequest,
    db: AsyncSession = Depends(get_db)
):
    """Обновление настроек бота"""
    # TODO: Получить tenant_id из контекста аутентификации
    tenant_id = UUID("11111111-1111-1111-1111-111111111111")  # Заглушка

    update_data = {}
    if request.name:
        update_data["name"] = request.name
    if request.status:
        update_data["status"] = request.status

    bot = await bot_service.update_bot(db, bot_id, tenant_id, **update_data)

    if not bot:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Bot not found"
        )

    return BotResponse(
        id=bot.id,
        name=bot.name,
        status=bot.status,
        webhook_url=bot.webhook_url,
        created_at=bot.created_at.isoformat()
    )


@router.delete("/{bot_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_bot(
    bot_id: UUID,
    db: AsyncSession = Depends(get_db)
):
    """Деактивация бота (soft delete)"""
    # TODO: Получить tenant_id из контекста аутентификации
    tenant_id = UUID("11111111-1111-1111-1111-111111111111")  # Заглушка

    success = await bot_service.delete_bot(db, bot_id, tenant_id)

    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Bot not found"
        )


@router.post("/{bot_id}/rotate-token", response_model=BotResponse)
async def rotate_bot_token(
    bot_id: UUID,
    new_token: str,
    db: AsyncSession = Depends(get_db)
):
    """Ротация токена бота"""
    # TODO: Получить tenant_id из контекста аутентификации
    tenant_id = UUID("11111111-1111-1111-1111-111111111111")  # Заглушка

    try:
        bot = await bot_service.rotate_token(db, bot_id, tenant_id, new_token)

        if not bot:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Bot not found"
            )

        return BotResponse(
            id=bot.id,
            name=bot.name,
            status=bot.status,
            webhook_url=bot.webhook_url,
            created_at=bot.created_at.isoformat()
        )
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
