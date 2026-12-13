"""
Сервис для работы с Redis: кэш, очереди, rate limiting, идемпотентность
"""

import hashlib
import json
from datetime import datetime
from typing import Any, Optional

import redis.asyncio as redis
from app.core.config import settings


class RedisService:
    """Асинхронный сервис для работы с Redis"""

    def __init__(self):
        self._client: Optional[redis.Redis] = None

    async def connect(self):
        """Установка соединения с Redis"""
        if self._client is None:
            self._client = redis.from_url(
                settings.REDIS_URL,
                max_connections=settings.REDIS_POOL_SIZE,
                decode_responses=True
            )

    async def disconnect(self):
        """Закрытие соединения"""
        if self._client:
            await self._client.close()
            self._client = None

    @property
    def client(self) -> redis.Redis:
        if self._client is None:
            raise RuntimeError("Redis not connected. Call connect() first.")
        return self._client

    # === Идемпотентность ===

    async def check_idempotency(self, update_id: int, bot_id: str, ttl_hours: int = 24) -> bool:
        """
        Проверка идемпотентности по update_id.
        Returns: True если update уже обработан, False если новый
        """
        key = f"idempotency:{bot_id}:{update_id}"
        # SET NX - установить если не существует
        result = await self.client.set(key, "1", nx=True, ex=ttl_hours * 3600)
        return result is None  # None означает что ключ уже существовал

    # === Rate Limiting (Token Bucket) ===

    async def check_rate_limit(
        self,
        tenant_id: str,
        limit: int,
        window_seconds: int = 60
    ) -> tuple[bool, int, int]:
        """
        Token Bucket rate limiting.
        Returns: (allowed, remaining, reset_time)
        """
        key = f"ratelimit:{tenant_id}"
        now = await self.client.time()
        current_time = int(now[0])

        pipe = self.client.pipeline()

        # Получаем текущее состояние
        pipe.hmget(key, "tokens", "last_update")
        result = await pipe.execute()
        tokens_data, last_update_data = result[0]

        if tokens_data is None:
            tokens = limit
            last_update = current_time
        else:
            tokens = float(tokens_data)
            last_update = int(last_update_data) if last_update_data else current_time

        # Пополняем токены
        time_passed = current_time - last_update
        tokens = min(limit, tokens + time_passed * (limit / window_seconds))

        # Проверяем запрос
        allowed = tokens >= 1
        if allowed:
            tokens -= 1

        # Сохраняем состояние
        await self.client.hmset(key, {"tokens": tokens, "last_update": current_time})
        await self.client.expire(key, window_seconds)

        remaining = int(tokens)
        reset_time = current_time + window_seconds

        return allowed, remaining, reset_time

    # === Semantic Cache ===

    async def get_exact_cache(self, normalized_text: str, tenant_id: str) -> Optional[str]:
        """L1 кэш - exact match по нормализованному тексту"""
        bucket = hashlib.sha256(normalized_text.encode()).hexdigest()[:8]
        key = f"cache:exact:{tenant_id}:{bucket}"
        cached = await self.client.hget(key, normalized_text)
        return cached

    async def set_exact_cache(
        self,
        normalized_text: str,
        tenant_id: str,
        response: str,
        ttl_hours: int = 24
    ):
        """Установка exact match кэша"""
        bucket = hashlib.sha256(normalized_text.encode()).hexdigest()[:8]
        key = f"cache:exact:{tenant_id}:{bucket}"
        await self.client.hset(key, normalized_text, response)
        await self.client.expire(key, ttl_hours * 3600)

    async def get_semantic_cache(self, embedding_key: str, tenant_id: str) -> Optional[str]:
        """L2 кэш - по хэшу эмбеддинга (упрощённая версия)"""
        key = f"cache:semantic:{tenant_id}:{embedding_key[:16]}"
        return await self.client.get(key)

    async def set_semantic_cache(
        self,
        embedding_key: str,
        tenant_id: str,
        response: str,
        ttl_hours: int = 24
    ):
        """Установка semantic кэша"""
        key = f"cache:semantic:{tenant_id}:{embedding_key[:16]}"
        await self.client.set(key, response, ex=ttl_hours * 3600)

    # === Redis Streams ===

    async def add_active_stream(self, tenant_id) -> None:
        """Регистрирует активный stream тенанта, чтобы воркеры его читали"""
        await self.client.sadd("active_tenant_streams", f"messages:{tenant_id}")

    async def get_active_streams(self) -> list[str]:
        """Возвращает список активных tenant stream-ов"""
        try:
            return list(await self.client.smembers("active_tenant_streams"))
        except Exception:
            return []

    async def publish_message(
        self,
        stream: str,
        message: dict,
        maxlen: int = 10000
    ) -> str:
        """Публикация сообщения в Redis Stream"""
        message_id = await self.client.xadd(
            stream,
            {"data": json.dumps(message)},
            maxlen=maxlen,
            approximate=True
        )
        return message_id

    async def consume_messages(
        self,
        streams: list[str],
        group: str,
        consumer: str,
        count: int = 10,
        block_ms: int = 5000
    ) -> list[tuple]:
        """Чтение сообщений из переданных Stream-ов через Consumer Group"""
        if not streams:
            return []

        # Создаём группу если не существует
        for stream in streams:
            try:
                await self.client.xgroup_create(stream, group, id="0", mkstream=True)
            except redis.ResponseError as e:
                if "already exists" not in str(e):
                    raise

        stream_map = {stream: ">" for stream in streams}
        messages = await self.client.xreadgroup(
            group,
            consumer,
            stream_map,
            count=count,
            block=block_ms
        )
        return messages if messages else []

    async def acknowledge_message(self, stream: str, group: str, message_id: str):
        """Подтверждение обработки сообщения"""
        await self.client.xack(stream, group, message_id)

    async def move_to_dlq(self, stream: str, message: dict, error: str):
        """Перемещение сообщения в Dead Letter Queue"""
        dlq_stream = f"dlq:{stream}"
        message["error"] = error
        message["failed_at"] = json.dumps(datetime.now().isoformat())
        await self.client.xadd(dlq_stream, {"data": json.dumps(message)})


# Глобальный экземпляр
redis_service = RedisService()


async def get_redis() -> RedisService:
    """Dependency для FastAPI"""
    await redis_service.connect()
    return redis_service
