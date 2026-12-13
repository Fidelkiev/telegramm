"""
Сервис для управления ботами и интеграции с Telegram Bot API
"""

from typing import List, Optional
from uuid import UUID

import httpx
import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.db.models import Bot, Tenant
from app.services.encryption_service import encryption_service
from app.services.redis_service import redis_service

logger = structlog.get_logger()


class BotService:
    """Сервис для управления Telegram ботами"""

    def __init__(self):
        self.telegram_api_url = "https://api.telegram.org/bot{token}"

    async def create_bot(
        self,
        db: AsyncSession,
        tenant_id: UUID,
        name: str,
        telegram_token: str
    ) -> Bot:
        """
        Создание нового бота
        1. Проверка валидности токена через Telegram API
        2. Шифрование токена
        3. Сохранение в БД
        4. Установка webhook
        """
        # Проверка токена
        bot_info = await self._validate_token(telegram_token)
        if not bot_info:
            raise ValueError("Invalid Telegram bot token")

        # Шифруем токен
        encrypted_token = await encryption_service.encrypt(telegram_token)

        # Создаём бота
        bot = Bot(
            tenant_id=tenant_id,
            name=name,
            encrypted_token=encrypted_token,
            webhook_url=f"https://api.tnc.app/api/v1/webhooks/telegram/{telegram_token.split(':')[0]}",
            status="active",
            settings={"bot_info": bot_info}
        )

        db.add(bot)
        await db.commit()
        await db.refresh(bot)

        # Устанавливаем webhook
        await self._set_webhook(telegram_token, bot.webhook_url)

        logger.info(
            "bot.created",
            bot_id=str(bot.id),
            tenant_id=str(tenant_id),
            telegram_username=bot_info.get("username")
        )

        return bot

    async def _validate_token(self, token: str) -> Optional[dict]:
        """Проверка валидности токена через Telegram API"""
        try:
            async with httpx.AsyncClient() as client:
                response = await client.get(
                    f"{self.telegram_api_url.format(token=token)}/getMe",
                    timeout=10.0
                )
                data = response.json()
                if data.get("ok"):
                    return data.get("result")
                return None
        except Exception as e:
            logger.error("bot.validate_token_failed", error=str(e))
            return None

    async def _set_webhook(self, token: str, webhook_url: str) -> bool:
        """Установка webhook для бота"""
        try:
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    f"{self.telegram_api_url.format(token=token)}/setWebhook",
                    json={
                        "url": webhook_url,
                        "secret_token": settings.TELEGRAM_WEBHOOK_SECRET,
                        "max_connections": 40,
                        "allowed_updates": ["message", "callback_query", "edited_message"]
                    },
                    timeout=10.0
                )
                data = response.json()
                if data.get("ok"):
                    logger.info("bot.webhook_set", url=webhook_url)
                    return True
                else:
                    logger.error("bot.webhook_failed", error=data.get("description"))
                    return False
        except Exception as e:
            logger.error("bot.webhook_error", error=str(e))
            return False

    async def _send_message(
        self,
        token: str,
        chat_id: int,
        text: str,
        reply_markup: Optional[dict] = None
    ) -> bool:
        """Отправка сообщения через Telegram Bot API"""
        try:
            payload = {
                "chat_id": chat_id,
                "text": text,
                "parse_mode": "HTML"
            }
            if reply_markup:
                payload["reply_markup"] = reply_markup

            async with httpx.AsyncClient() as client:
                response = await client.post(
                    f"{self.telegram_api_url.format(token=token)}/sendMessage",
                    json=payload,
                    timeout=30.0
                )
                data = response.json()
                if data.get("ok"):
                    return True
                else:
                    logger.error("bot.send_message_failed", error=data.get("description"))
                    return False
        except Exception as e:
            logger.error("bot.send_message_error", error=str(e))
            return False

    async def send_message(
        self,
        db: AsyncSession,
        bot_id: UUID,
        chat_id: int,
        text: str,
        reply_markup: Optional[dict] = None
    ) -> bool:
        """Отправка сообщения от имени бота"""
        # Получаем бота
        bot = await db.get(Bot, bot_id)
        if not bot or bot.status != "active":
            logger.error("bot.not_found_or_inactive", bot_id=str(bot_id))
            return False

        # Дешифруем токен
        token = await encryption_service.decrypt(bot.encrypted_token)

        # Отправляем сообщение
        return await self._send_message(token, chat_id, text, reply_markup)

    async def get_bot_by_token_prefix(
        self,
        db: AsyncSession,
        token_prefix: str
    ) -> Optional[Bot]:
        """Поиск бота по префиксу токена"""
        # Получаем всех ботов tenant (RLS ограничит)
        result = await db.execute(select(Bot).where(Bot.status == "active"))
        bots = result.scalars().all()

        # Ищем по префиксу (первая часть токена до ':')
        for bot in bots:
            try:
                decrypted = await encryption_service.decrypt(bot.encrypted_token)
                if decrypted.startswith(token_prefix):
                    return bot
            except Exception:
                continue

        return None

    async def list_bots(
        self,
        db: AsyncSession,
        tenant_id: UUID
    ) -> List[Bot]:
        """Список ботов tenant"""
        result = await db.execute(
            select(Bot)
            .where(Bot.tenant_id == tenant_id)
            .order_by(Bot.created_at.desc())
        )
        return result.scalars().all()

    async def update_bot(
        self,
        db: AsyncSession,
        bot_id: UUID,
        tenant_id: UUID,
        **kwargs
    ) -> Optional[Bot]:
        """Обновление настроек бота"""
        bot = await db.get(Bot, bot_id)
        if not bot or bot.tenant_id != tenant_id:
            return None

        for key, value in kwargs.items():
            if hasattr(bot, key):
                setattr(bot, key, value)

        await db.commit()
        await db.refresh(bot)

        logger.info("bot.updated", bot_id=str(bot_id))
        return bot

    async def delete_bot(
        self,
        db: AsyncSession,
        bot_id: UUID,
        tenant_id: UUID
    ) -> bool:
        """Деактивация бота (soft delete)"""
        bot = await db.get(Bot, bot_id)
        if not bot or bot.tenant_id != tenant_id:
            return False

        bot.status = "deleted"
        await db.commit()

        # Удаляем webhook
        try:
            token = await encryption_service.decrypt(bot.encrypted_token)
            async with httpx.AsyncClient() as client:
                await client.post(
                    f"{self.telegram_api_url.format(token=token)}/deleteWebhook",
                    timeout=10.0
                )
        except Exception as e:
            logger.error("bot.delete_webhook_failed", error=str(e))

        logger.info("bot.deleted", bot_id=str(bot_id))
        return True

    async def rotate_token(
        self,
        db: AsyncSession,
        bot_id: UUID,
        tenant_id: UUID,
        new_token: str
    ) -> Optional[Bot]:
        """Ротация токена бота"""
        # Проверяем новый токен
        bot_info = await self._validate_token(new_token)
        if not bot_info:
            raise ValueError("Invalid new token")

        bot = await db.get(Bot, bot_id)
        if not bot or bot.tenant_id != tenant_id:
            return None

        # Удаляем старый webhook
        try:
            old_token = await encryption_service.decrypt(bot.encrypted_token)
            async with httpx.AsyncClient() as client:
                await client.post(
                    f"{self.telegram_api_url.format(token=old_token)}/deleteWebhook",
                    timeout=10.0
                )
        except Exception as e:
            logger.error("bot.rotate_delete_webhook_failed", error=str(e))

        # Обновляем токен
        bot.encrypted_token = await encryption_service.encrypt(new_token)
        bot.webhook_url = f"https://api.tnc.app/api/v1/webhooks/telegram/{new_token.split(':')[0]}"
        bot.settings["bot_info"] = bot_info

        await db.commit()
        await db.refresh(bot)

        # Устанавливаем новый webhook
        await self._set_webhook(new_token, bot.webhook_url)

        logger.info("bot.token_rotated", bot_id=str(bot_id))
        return bot


# Глобальный экземпляр
bot_service = BotService()
