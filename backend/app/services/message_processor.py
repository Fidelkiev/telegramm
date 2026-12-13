"""
Worker для обработки сообщений из Redis Streams
Полный pipeline: получение сообщения → RAG → отправка ответа
"""

import asyncio
import json
from typing import Optional
from uuid import UUID, uuid4

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.db.models import Chat, Message, UsageEvent
from app.services.bot_service import bot_service
from app.services.callback_service import callback_service
from app.services.intent_service import IntentType, intent_service
from app.services.llm_service import LLMRequest, llm_service
from app.services.rag_service import rag_service
from app.services.redis_service import redis_service

logger = structlog.get_logger()


class MessageProcessor:
    """Процессор сообщений из Telegram"""

    def __init__(self):
        self.running = False

    async def start(self):
        """Запуск worker-а"""
        self.running = True
        logger.info("message_processor.started")

        # Запускаем несколько consumer-ов
        tasks = [
            asyncio.create_task(self._consume_loop(f"worker-{i}"))
            for i in range(3)  # 3 параллельных воркера
        ]

        await asyncio.gather(*tasks)

    async def stop(self):
        """Остановка worker-а"""
        self.running = False
        logger.info("message_processor.stopped")

    async def _consume_loop(self, consumer_name: str):
        """Цикл обработки сообщений"""
        while self.running:
            try:
                # Подключаемся к Redis
                await redis_service.connect()

                # Читаем сообщения из всех активных tenant stream-ов
                streams = await redis_service.get_active_streams()
                if not streams:
                    await asyncio.sleep(1)
                    continue

                messages = await redis_service.consume_messages(
                    streams=streams,
                    group="tnc-processors",
                    consumer=consumer_name,
                    count=10,
                    block_ms=5000
                )

                for stream_name, stream_messages in messages:
                    for message_id, fields in stream_messages:
                        try:
                            data = json.loads(fields.get(b"data", b"{}").decode())
                            await self._process_message(message_id, data)

                            # Подтверждаем обработку
                            await redis_service.acknowledge_message(
                                stream_name, "tnc-processors", message_id
                            )
                        except Exception as e:
                            logger.error(
                                "message_processor.process_error",
                                message_id=message_id,
                                error=str(e)
                            )
                            # Отправляем в DLQ после N попыток
                            await redis_service.move_to_dlq(
                                stream_name, data, str(e)
                            )

            except Exception as e:
                logger.error("message_processor.consume_error", error=str(e))
                await asyncio.sleep(5)

    async def _process_message(self, message_id: str, data: dict):
        """Обработка одного сообщения"""
        bot_id = UUID(data["bot_id"])
        tenant_id = UUID(data["tenant_id"])
        update_id = data["update_id"]

        # Проверяем тип сообщения
        callback_query = data.get("callback_query")
        message_data = data.get("message")

        if not callback_query and not message_data:
            logger.warning("message_processor.no_message_data", update_id=update_id)
            return

        # Создаём сессию БД для обработки
        from app.db.session import AsyncSessionLocal

        async with AsyncSessionLocal() as db:
            try:
                # Если это callback_query - обрабатываем отдельно
                if callback_query:
                    await self._process_callback(db, bot_id, tenant_id, callback_query)
                    return

                # Обычное сообщение
                chat_data = message_data.get("chat", {})
                user_data = message_data.get("from", {})
                text = message_data.get("text", "")

                chat_telegram_id = chat_data.get("id")
                user_telegram_id = user_data.get("id")
                username = user_data.get("username", "Unknown")

                logger.info(
                    "message_processor.processing",
                    update_id=update_id,
                    bot_id=str(bot_id),
                    chat_id=chat_telegram_id,
                    text_preview=text[:50] if text else ""
                )

                # 1. Находим или создаём чат
                chat = await self._get_or_create_chat(
                    db, bot_id, tenant_id, chat_telegram_id, username
                )

                # История диалога (до сохранения текущего сообщения,
                # чтобы не дублировать текущий запрос в контексте)
                chat_history = await self._get_chat_history(db, chat.id)

                # 2. Сохраняем сообщение пользователя
                user_message = Message(
                    id=uuid4(),
                    chat_id=chat.id,
                    tenant_id=tenant_id,
                    role="user",
                    content=text,
                    metadata={
                        "telegram_message_id": message_data.get("message_id"),
                        "telegram_user_id": user_telegram_id,
                        "update_id": update_id
                    }
                )
                db.add(user_message)
                await db.commit()

                # 3. Классификация интента
                intent = await intent_service.classify(text)
                is_fallback = intent_service.should_fallback_to_operator(intent)

                # 4. Определяем, нужен ли fallback на оператора
                if is_fallback:
                    await self._handle_operator_handoff(
                        db, bot_id, tenant_id, chat, text, intent
                    )
                    response_text = "I'm connecting you with a human operator. Please wait..."
                    rag_response = None
                else:
                    # 5. RAG запрос
                    rag_response = await rag_service.query(
                        query=text,
                        tenant_id=str(tenant_id),
                        db=db,
                        chat_history=chat_history
                    )
                    response_text = rag_response.answer

                    # 6. Сохраняем usage для биллинга
                    usage = UsageEvent(
                        id=uuid4(),
                        tenant_id=tenant_id,
                        bot_id=bot_id,
                        event_type="llm_request",
                        tokens_in=rag_response.tokens_in,
                        tokens_out=rag_response.tokens_out,
                        cost_usd=rag_response.cost_usd,
                        model=rag_response.model
                    )
                    db.add(usage)
                    await db.commit()

                # 7. Создаём ответ бота заранее — его id нужен для callback_data кнопок
                bot_message = Message(
                    id=uuid4(),
                    chat_id=chat.id,
                    tenant_id=tenant_id,
                    role="assistant",
                    content=response_text,
                    model=None if is_fallback else rag_response.model,
                    intent_type=intent.intent.value,
                    confidence=intent.confidence
                )
                db.add(bot_message)
                await db.commit()

                # 8. Отправляем ответ через Telegram с inline keyboard
                reply_markup = None
                if not is_fallback:
                    reply_markup = {
                        "inline_keyboard": [
                            [
                                {"text": "👍", "callback_data": f"feedback:like:{bot_message.id}"},
                                {"text": "👎", "callback_data": f"feedback:dislike:{bot_message.id}"}
                            ],
                            [
                                {"text": "🧑‍💼 Оператор", "callback_data": "operator:request"}
                            ]
                        ]
                    }

                await bot_service.send_message(
                    db=db,
                    bot_id=bot_id,
                    chat_id=chat_telegram_id,
                    text=response_text,
                    reply_markup=reply_markup
                )

                logger.info(
                    "message_processor.completed",
                    update_id=update_id,
                    chat_id=str(chat.id),
                    response_preview=response_text[:50]
                )

            except Exception as e:
                logger.error(
                    "message_processor.error",
                    update_id=update_id,
                    error=str(e)
                )
                await db.rollback()
                raise

    async def _get_or_create_chat(
        self,
        db: AsyncSession,
        bot_id: UUID,
        tenant_id: UUID,
        telegram_chat_id: int,
        username: str
    ) -> Chat:
        """Находим или создаём чат"""
        from sqlalchemy import select

        result = await db.execute(
            select(Chat).where(
                Chat.bot_id == bot_id,
                Chat.telegram_chat_id == telegram_chat_id
            )
        )
        chat = result.scalar_one_or_none()

        if not chat:
            chat = Chat(
                id=uuid4(),
                bot_id=bot_id,
                tenant_id=tenant_id,
                telegram_chat_id=telegram_chat_id,
                status="active",
                user_data={"username": username}
            )
            db.add(chat)
            await db.commit()
            await db.refresh(chat)

            logger.info(
                "chat.created",
                chat_id=str(chat.id),
                telegram_chat_id=telegram_chat_id
            )

        return chat

    async def _get_chat_history(
        self,
        db: AsyncSession,
        chat_id: UUID,
        limit: int = 5
    ) -> list[dict]:
        """Последние N сообщений чата (старые → новые) для контекста LLM"""
        from sqlalchemy import select

        result = await db.execute(
            select(Message)
            .where(Message.chat_id == chat_id)
            .order_by(Message.created_at.desc())
            .limit(limit)
        )
        messages = result.scalars().all()
        return [
            {"role": m.role, "content": m.content}
            for m in reversed(messages)
        ]

    async def _handle_operator_handoff(
        self,
        db: AsyncSession,
        bot_id: UUID,
        tenant_id: UUID,
        chat: Chat,
        text: str,
        intent
    ):
        """Обработка передачи на оператора"""
        from app.db.models import OperatorSession

        # Создаём сессию handoff
        session = OperatorSession(
            id=uuid4(),
            chat_id=chat.id,
            tenant_id=tenant_id,
            status="pending",
            context={
                "user_message": text,
                "intent": intent.intent.value,
                "confidence": intent.confidence
            }
        )
        db.add(session)
        await db.commit()

        # Обновляем статус чата
        chat.status = "handoff"
        await db.commit()

        logger.info(
            "operator.handoff_created",
            session_id=str(session.id),
            chat_id=str(chat.id)
        )

        # TODO: Отправка уведомления операторам (Telegram/email)

    async def _process_callback(
        self,
        db: AsyncSession,
        bot_id: UUID,
        tenant_id: UUID,
        callback_query: dict
    ):
        """Обработка callback_query от inline keyboard"""
        callback_data = callback_query.get("data", "")
        message = callback_query.get("message", {})
        chat_id = message.get("chat", {}).get("id")
        message_id = message.get("message_id")
        user_id = callback_query.get("from", {}).get("id")

        await callback_service.process_callback(
            db=db,
            bot_id=bot_id,
            tenant_id=tenant_id,
            callback_data=callback_data,
            chat_id=chat_id,
            message_id=message_id,
            user_id=user_id
        )


# Глобальный экземпляр
message_processor = MessageProcessor()
