# ADR-002: Redis Streams вместо RabbitMQ для очередей

## Status
Accepted

## Context
Требуется система очередей для:
- Входящих сообщений от Telegram
- AI-задач (LLM вызовы)
- DLQ (Dead Letter Queue)
- Rate limiting

Варианты:
1. **RabbitMQ**
   - Зрелый брокер, routing топологии
   - Сложность в управлении, требует отдельного сервиса
   
2. **Redis Streams**
   - Встроен в Redis (уже используется для кэша)
   - Consumer Groups для распределённой обработки
   - Простота операционной поддержки

## Decision
Использовать Redis Streams для MVP:

- `messages:{tenant_id}` — основной стрим
- `ai_tasks` — задачи на LLM
- `dlq:{stream_name}` — Dead Letter Queue
- Redis Consumer Groups для горизонтального масштабирования

RabbitMQ добавляется в v2 при необходимости routing topology.

## Consequences

### Positive
- Единая система для кэша и очередей
- Меньше инфраструктуры для поддержки
- Хорошая производительность для текущих требований

### Negative
- Нет встроенного routing (topic/fanout)
- Ограниченная видимость очередей vs RabbitMQ Management
- Данные в памяти ( persistence требует AOF/RDB)

## Migration Path
Архитектурный шов заложен:
```python
class MessageBroker(ABC):
    @abstractmethod
    async def publish(self, stream: str, message: dict) -> None: ...
    
    @abstractmethod
    async def consume(self, stream: str, group: str) -> list: ...

# Redis реализация для MVP
# RabbitMQ реализация для v2
```
