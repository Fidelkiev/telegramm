"""
Обработка webhook-ов от Telegram
"""

import asyncio
import hmac
import hashlib
from typing import Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
import structlog

from app.core.config import settings
from app.db.session import get_db
from app.services.bot_service import bot_service
from app.services.redis_service import RedisService, get_redis
from app.services.encryption_service import encryption_service

logger = structlog.get_logger()

router = APIRouter()


class TelegramUpdate(BaseModel):
    """Модель входящего обновления от Telegram"""
    update_id: int
    message: Optional[dict] = None
    edited_message: Optional[dict] = None
    callback_query: Optional[dict] = None


async def verify_telegram_secret(
    request: Request,
    secret_token: Optional[str] = Header(None, alias="X-Telegram-Bot-Api-Secret-Token")
):
    """
    Верификация секретного токена Telegram
    """
    if settings.ENV == "development" and not settings.TELEGRAM_WEBHOOK_SECRET:
        return True

    if not secret_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing X-Telegram-Bot-Api-Secret-Token header"
        )

    if not hmac.compare_digest(
        secret_token.encode(), (settings.TELEGRAM_WEBHOOK_SECRET or "").encode()
    ):
        logger.warning(
            "webhook.invalid_secret",
            provided=secret_token[:10] + "..." if secret_token else None
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid secret token"
        )

    return True


@router.post("/telegram/{bot_token}", status_code=status.HTTP_200_OK)
async def telegram_webhook(
    bot_token: str,
    update: TelegramUpdate,
    request: Request,
    redis: RedisService = Depends(get_redis),
    db: AsyncSession = Depends(get_db),
    verified: bool = Depends(verify_telegram_secret)
):
    """
    Обработчик webhook-ов от Telegram

    - Идемпотентность по update_id (Redis SET NX)
    - Поиск бота по токену
    - Rate limiting по tenant
    - Постановка в очередь Redis Streams
    """
    # 1. Проверка идемпотентности по update_id
    is_duplicate = await redis.check_idempotency(
        update_id=update.update_id,
        bot_id=bot_token[:20]
    )
    if is_duplicate:
        logger.info(
            "webhook.duplicate_update",
            update_id=update.update_id,
            bot_token_prefix=bot_token[:10]
        )
        return {"ok": True, "update_id": update.update_id, "status": "duplicate"}

    # 2. Поиск бота по токену
    bot = await bot_service.get_bot_by_token_prefix(db, bot_token)
    if not bot:
        logger.warning(
            "webhook.bot_not_found",
            bot_token_prefix=bot_token[:10]
        )
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Bot not found"
        )

    # 3. Rate limiting по tenant
    allowed, remaining, reset_time = await redis.check_rate_limit(
        tenant_id=str(bot.tenant_id),
        limit=settings.RATE_LIMIT_DEFAULT_RPS * 60,  # messages per minute
        window_seconds=60
    )

    if not allowed:
        logger.warning(
            "webhook.rate_limit_exceeded",
            tenant_id=str(bot.tenant_id),
            bot_id=str(bot.id)
        )
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Rate limit exceeded"
        )

    # 4. Подготовка сообщения для очереди
    message_data = {
        "update_id": update.update_id,
        "bot_id": str(bot.id),
        "tenant_id": str(bot.tenant_id),
        "bot_token": bot_token,
        "message": update.message,
        "edited_message": update.edited_message,
        "callback_query": update.callback_query,
        "received_at": str(asyncio.get_running_loop().time())
    }

    # 5. Публикация в Redis Stream
    try:
        stream_name = f"messages:{bot.tenant_id}"
        message_id = await redis.publish_message(
            stream=stream_name,
            message=message_data
        )

        # Регистрируем stream как активный, чтобы воркеры его читали
        await redis.add_active_stream(bot.tenant_id)

        logger.info(
            "webhook.queued",
            update_id=update.update_id,
            bot_id=str(bot.id),
            tenant_id=str(bot.tenant_id),
            stream=stream_name,
            message_id=message_id
        )

        return {
            "ok": True,
            "update_id": update.update_id,
            "queued": True,
            "message_id": message_id
        }

    except Exception as e:
        logger.error(
            "webhook.queue_failed",
            update_id=update.update_id,
            error=str(e)
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to queue message"
        )
