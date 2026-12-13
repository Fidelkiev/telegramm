"""
Сервис для обработки callback query от Telegram (кнопки inline keyboard)
"""

from typing import Optional
from uuid import UUID

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Feedback, Message
from app.services.bot_service import bot_service

logger = structlog.get_logger()


class CallbackService:
    """Обработка callback-ов от inline keyboard"""

    # Команды callback_data
    CMD_FEEDBACK_LIKE = "feedback:like"
    CMD_FEEDBACK_DISLIKE = "feedback:dislike"
    CMD_OPERATOR_REQUEST = "operator:request"
    CMD_CLOSE_CHAT = "chat:close"

    async def process_callback(
        self,
        db: AsyncSession,
        bot_id: UUID,
        tenant_id: UUID,
        callback_data: str,
        chat_id: int,
        message_id: int,
        user_id: int
    ) -> bool:
        """
        Обработка callback query
        Returns: True если обработан успешно
        """
        logger.info(
            "callback.received",
            bot_id=str(bot_id),
            callback_data=callback_data,
            chat_id=chat_id,
            user_id=user_id
        )

        # Парсим callback_data (формат: command:param1:param2)
        parts = callback_data.split(":")
        command = parts[0] if parts else ""

        handlers = {
            "feedback": self._handle_feedback,
            "operator": self._handle_operator_request,
            "chat": self._handle_chat_command,
        }

        handler = handlers.get(command)
        if handler:
            return await handler(
                db, bot_id, tenant_id, parts, chat_id, message_id, user_id
            )

        logger.warning("callback.unknown_command", command=command)
        return False

    async def _handle_feedback(
        self,
        db: AsyncSession,
        bot_id: UUID,
        tenant_id: UUID,
        parts: list,
        chat_id: int,
        message_id: int,
        user_id: int
    ) -> bool:
        """Обработка feedback (👍/👎)"""
        if len(parts) < 2:
            return False

        feedback_type = parts[1]
        # Пытаемся найти message_id из parts[2] если есть
        target_message_id = parts[2] if len(parts) > 2 else None

        score = 1 if feedback_type == "like" else -1

        # Находим сообщение в БД по telegram_message_id
        result = await db.execute(
            select(Message).where(
                Message.metadata["telegram_message_id"].as_string() == str(message_id)
            )
        )
        message = result.scalar_one_or_none()

        if not message:
            # Или создаём фидбэк без привязки к сообщению
            logger.warning(
                "callback.message_not_found",
                telegram_message_id=message_id
            )
            return False

        # Создаём или обновляем фидбэк
        result = await db.execute(
            select(Feedback).where(Feedback.message_id == message.id)
        )
        existing = result.scalar_one_or_none()

        if existing:
            existing.score = score
        else:
            feedback = Feedback(
                message_id=message.id,
                tenant_id=tenant_id,
                score=score,
                comment="Inline keyboard feedback"
            )
            db.add(feedback)

        await db.commit()

        # Отправляем подтверждение
        confirmation = "Спасибо за оценку! 👍" if score > 0 else "Спасибо за оценку! 👎"
        await bot_service.send_message(
            db=db,
            bot_id=bot_id,
            chat_id=chat_id,
            text=confirmation
        )

        logger.info(
            "callback.feedback_saved",
            message_id=str(message.id),
            score=score
        )

        return True

    async def _handle_operator_request(
        self,
        db: AsyncSession,
        bot_id: UUID,
        tenant_id: UUID,
        parts: list,
        chat_id: int,
        message_id: int,
        user_id: int
    ) -> bool:
        """Обработка запроса оператора через кнопку"""
        from app.db.models import Chat, OperatorSession

        # Находим чат
        result = await db.execute(
            select(Chat).where(
                Chat.bot_id == bot_id,
                Chat.telegram_chat_id == chat_id
            )
        )
        chat = result.scalar_one_or_none()

        if not chat:
            logger.error("callback.chat_not_found", chat_id=chat_id)
            return False

        # Создаём сессию handoff
        session = OperatorSession(
            chat_id=chat.id,
            tenant_id=tenant_id,
            status="pending",
            context={
                "trigger": "button_callback",
                "user_id": user_id
            }
        )
        db.add(session)

        chat.status = "handoff"
        await db.commit()

        # Отправляем подтверждение
        await bot_service.send_message(
            db=db,
            bot_id=bot_id,
            chat_id=chat_id,
            text="Соединяю с оператором... Ожидайте ⏳"
        )

        logger.info(
            "callback.operator_requested",
            chat_id=str(chat.id),
            session_id=str(session.id)
        )

        return True

    async def _handle_chat_command(
        self,
        db: AsyncSession,
        bot_id: UUID,
        tenant_id: UUID,
        parts: list,
        chat_id: int,
        message_id: int,
        user_id: int
    ) -> bool:
        """Обработка команд чата (close и т.д.)"""
        if len(parts) < 2:
            return False

        subcommand = parts[1]

        if subcommand == "close":
            from app.db.models import Chat

            result = await db.execute(
                select(Chat).where(
                    Chat.bot_id == bot_id,
                    Chat.telegram_chat_id == chat_id
                )
            )
            chat = result.scalar_one_or_none()

            if chat:
                chat.status = "closed"
                await db.commit()

                await bot_service.send_message(
                    db=db,
                    bot_id=bot_id,
                    chat_id=chat_id,
                    text="Чат закрыт. Если у вас будут новые вопросы, просто напишите! 👋"
                )

                logger.info("callback.chat_closed", chat_id=str(chat.id))
                return True

        return False

    def create_feedback_keyboard(self, message_id: str) -> dict:
        """Создание inline keyboard для feedback"""
        return {
            "inline_keyboard": [
                [
                    {"text": "👍", "callback_data": f"feedback:like:{message_id}"},
                    {"text": "👎", "callback_data": f"feedback:dislike:{message_id}"}
                ]
            ]
        }

    def create_operator_keyboard(self) -> dict:
        """Создание inline keyboard с кнопкой оператора"""
        return {
            "inline_keyboard": [
                [
                    {"text": "🧑‍💼 Позвать оператора", "callback_data": "operator:request"}
                ]
            ]
        }


# Глобальный экземпляр
callback_service = CallbackService()
