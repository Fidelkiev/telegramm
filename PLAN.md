# PLAN.md — Telegram Nexus Core 2.0 (repo `telegramm`)

Статус: подготовка к закрытому пилоту на проекте ГОРИЗОНТ (один тенант).
Обновлено: 2026-12-13

## ✅ Сделано

### Блок 1 — очереди и контекст
- `backend/app/services/message_processor.py` — устранён `UnboundLocalError` (`bot_message` создаётся до кнопок); история последних 5 сообщений передаётся в RAG; чтение стримов через `active_tenant_streams`.
- `backend/app/services/redis_service.py` — `consume_messages` принимает список стримов; добавлены `add_active_stream` / `get_active_streams`.
- `backend/app/api/v1/endpoints/webhooks.py` — `SADD active_tenant_streams` при вебхуке; `asyncio.get_running_loop()`.
- `backend/app/services/callback_service.py` — фидбэк ищет сообщение по id из `callback_data`.

### Блок 2 — JWT + RLS
- `backend/app/core/security.py` (новый) — `create_access_token`, `get_current_tenant_id` (JWT), `get_tenant_db` (`set_config('app.current_tenant', …, true)`).
- `bots.py` / `documents.py` / `chats.py` — убран хардкод `tenant_id`, эндпоинты требуют Bearer-токен. Поправлен импорт `Optional` в `bots.py`.

### Блок 3 — readiness + конфиг
- `backend/app/main.py` — `/ready` делает `SELECT 1` + Redis `PING`, при сбое 503.
- `backend/app/api/v1/endpoints/health.py` — `/api/v1/health/db` → 503 при сбое.
- `backend/app/core/config.py` — `DEBUG=False`, `KMS_PROVIDER="local"`, явный `SECRET_KEY`-плейсхолдер.

### Блок 4 — БД / Alembic / Docker
- `backend/alembic/versions/001_initial_schema.py` (новый) — полная схема, `CREATE EXTENSION vector`, `ENABLE + FORCE ROW LEVEL SECURITY`, роль `app_user`.
- `docker-compose.yml` — образ `pgvector/pgvector:pg16`, автозапуск `alembic upgrade head`, сервис `worker`.

### Быстрые правки
- `webhooks.py` — `hmac.compare_digest` вместо `!=`.
- `redis_service.py` — exact-кэш на `sha256` вместо `hash()`.
- `bot_service.py` — убран `parse_mode="HTML"` (без экранирования).
- `llm_service.py` — дефолт-провайдер падает на Anthropic, если задан только он.
- `intent_service.py` — убран хардкод `model="gpt-4o-mini"`.

## 🔲 Осталось (по приоритету)

### P0
1. **Включить RLS реально.** Роль `app_user` (LOGIN/PASSWORD), переключить `DATABASE_URL` на `app_user`, проставить `app.current_tenant` в вебхуке и воркере. Сейчас подключаемся суперпользователем `tnc` → RLS обходится.
2. **Починить тесты.** `conftest.py` использует SQLite, несовместимый с типом `VECTOR`; нужен Postgres-контейнер + мок Redis.

### P1
3. **Rate-limit** — атомарность через Lua-скрипт (сейчас гонка).
4. **`get_bot_by_token_prefix`** — убрать O(N)-расшифровку всех ботов (индексированный поиск).

## Проверка

```bash
cd "D:\федор\код\telegram service\telegramm"
docker compose up -d --build
curl http://localhost:8000/ready
cd backend && pytest -q
```

## .env (заполнить вручную)

`SECRET_KEY`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_WEBHOOK_SECRET`, `OPENAI_API_KEY` / `ANTHROPIC_API_KEY`.

## Токен для админ-API (эндпоинты теперь под JWT)

```bash
cd backend
python -c "from app.core.security import create_access_token; print(create_access_token('<tenant-uuid>'))"
```
