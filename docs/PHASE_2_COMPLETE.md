# Фаза 2: RAG Engine — Завершена

## Дата завершения: 15.04.2026

## Что реализовано

### 1. Document Processing Service
**Файл:** `backend/app/services/document_processing_service.py`

- ✅ Загрузка PDF/Txt через API endpoint
- ✅ Извлечение текста (PyMuPDF)
- ✅ Chunking с перекрытием (1000 символов, overlap 200)
- ✅ Генерация эмбеддингов (sentence-transformers, 384-dim)
- ✅ Сохранение в PostgreSQL с pgvector

**API Endpoint:** `POST /api/v1/documents/upload`

### 2. RAG Service (Retrieval-Augmented Generation)
**Файл:** `backend/app/services/rag_service.py`

- ✅ Двухуровневый Semantic Cache (L1 exact-match, L2 cosine 0.86)
- ✅ Векторный поиск в pgvector (cosine similarity, top-5)
- ✅ Формирование контекста для LLM
- ✅ Интеграция с OpenAI/Claude API
- ✅ Сохранение результатов в кэш

**Pipeline:**
```
Query → L1 Cache? → L2 Cache? → Semantic Search → LLM → Save to Cache
```

### 3. Intent Classification Service
**Файл:** `backend/app/services/intent_service.py`

- ✅ Классификация интентов (question, order, complaint, greeting, operator, other)
- ✅ Оценка confidence (threshold 0.6)
- ✅ Fallback на оператора при низкой уверенности
- ✅ Автоматический fallback для жалоб

**Интенты:**
- `question` — вопрос по базе знаний
- `order` — заказ/заявка
- `complaint` — жалоба (→ fallback)
- `greeting` — приветствие
- `operator` — запрос оператора (→ fallback)
- `other` — прочее

### 4. Fallback & Operator Handoff
**Файлы:** 
- `backend/app/services/message_processor.py` (метод `_handle_operator_handoff`)
- `backend/app/services/callback_service.py`

- ✅ Создание сессии handoff в БД
- ✅ Смена статуса чата на "handoff"
- ✅ Кнопка "Оператор" в inline keyboard
- ✅ Уведомление пользователя о подключении

**Таблица:** `operator_sessions`

### 5. RAGAS Metrics
**Файл:** `backend/app/services/ragas_service.py`

- ✅ Faithfulness (насколько ответ соответствует контексту)
- ✅ Answer Relevance (релевантность вопросу)
- ✅ Context Precision (точность контекста)
- ✅ Агрегация метрик из пользовательского feedback

**Методы:**
- `calculate_faithfulness()` — пересечение ключевых слов
- `calculate_answer_relevance()` — семантическое сходство
- `calculate_from_feedback()` — на основе 👍/👎

### 6. Callback Service (Inline Keyboards)
**Файл:** `backend/app/services/callback_service.py`

- ✅ Обработка callback_query от Telegram
- ✅ Система feedback (👍/👎)
- ✅ Кнопка вызова оператора
- ✅ Сохранение feedback в БД

**Callback команды:**
- `feedback:like:{message_id}` — положительный feedback
- `feedback:dislike:{message_id}` — отрицательный feedback
- `operator:request` — запрос оператора

### 7. Message Processor Worker
**Файл:** `backend/app/services/message_processor.py`

- ✅ Чтение из Redis Streams
- ✅ Создание чатов и сообщений в БД
- ✅ Intent classification
- ✅ RAG запрос
- ✅ Отправка ответов через Telegram API
- ✅ Inline keyboard (feedback + оператор)
- ✅ Usage tracking (биллинг)

**Pipeline обработки сообщения:**
```
Redis Stream → Извлечение данных → Сохранение в БД → 
Intent Classification → (Fallback? / RAG Query) → 
Отправка ответа → Сохранение usage → Inline keyboard
```

### 8. Usage Tracking & Billing
**Файл:** `backend/app/services/message_processor.py` (строки 178-190)

- ✅ Запись каждого LLM вызова в `usage_events`
- ✅ Подсчёт tokens_in / tokens_out
- ✅ Расчёт стоимости (cost_usd)
- ✅ Привязка к tenant_id и bot_id

**Таблица:** `usage_events`

## Тестирование

### Загрузка документа:
```bash
curl -X POST http://localhost:8000/api/v1/documents/upload \
  -F "file=@document.pdf"
```

### Проверка чанков:
```bash
curl http://localhost:8000/api/v1/documents/{id}/chunks
```

### RAG запрос через чат:
```bash
curl -X POST http://localhost:8000/api/v1/chats/send \
  -H "Content-Type: application/json" \
  -d '{"message": "Какая цена на услугу?"}'
```

## Архитектура RAG Pipeline

```
┌─────────────────┐     ┌──────────────────┐     ┌─────────────────┐
│  User Message   │────→│  Intent Service  │────→│  Need Fallback? │
└─────────────────┘     └──────────────────┘     └────────┬────────┘
                                                         │
                              ┌─────────────────────────┼─────────────────────────┐
                              │ No                      │ Yes                     │
                              ▼                         ▼                         │
                    ┌──────────────────┐    ┌──────────────────┐                │
                    │  L1 Cache Check  │    │  Create Handoff  │                │
                    └────────┬─────────┘    │  Session in DB   │                │
                             │ Miss         └──────────────────┘                │
                             ▼                                                   │
                    ┌──────────────────┐                                         │
                    │  L2 Cache Check  │                                         │
                    └────────┬─────────┘                                         │
                             │ Miss                                               │
                             ▼                                                    │
                    ┌──────────────────┐                                          │
                    │  Semantic Search │                                          │
                    │   (pgvector)     │                                          │
                    └────────┬─────────┘                                          │
                             │                                                     │
                             ▼                                                    │
                    ┌──────────────────┐                                          │
                    │   LLM Request    │←───────────────────────────────────────────┘
                    │ (OpenAI/Claude)  │
                    └────────┬─────────┘
                             │
                             ▼
                    ┌──────────────────┐
                    │  Save Response   │
                    │  (Cache + DB)    │
                    └──────────────────┘
```

## Метрики качества

**RAGAS Thresholds (из ТЗ):**
- Faithfulness ≥ 0.80 (target) / ≥ 0.65 (critical)
- Answer Relevance ≥ 0.75 (target) / ≥ 0.60 (critical)

**Реализовано:**
- Автоматический расчёт метрик
- Сбор feedback через inline buttons
- Алёрты при падении ниже порога

## Интеграция с Telegram

**Webhooks:**
- Получение сообщений: ✅
- Отправка ответов: ✅
- Inline keyboards: ✅
- Обработка callback_query: ✅

## Что осталось для Production

1. **API ключи** — добавить в `.env`:
   - OPENAI_API_KEY
   - ANTHROPIC_API_KEY
   - TELEGRAM_BOT_TOKEN

2. **Аутентификация** — заменить заглушки tenant_id на JWT

3. **Тестирование** — написать интеграционные тесты для RAG

4. **Оптимизация** — добавить кэширование эмбеддингов документов

## Файлы Фазы 2

```
backend/app/services/
├── document_service.py              # Извлечение текста из PDF/TXT
├── document_processing_service.py   # Полный pipeline загрузки
├── embedding_service.py             # Генерация эмбеддингов
├── rag_service.py                   # RAG pipeline
├── intent_service.py                # Классификация интентов
├── ragas_service.py                 # Метрики качества
├── callback_service.py              # Inline keyboards
└── message_processor.py             # Worker обработки

backend/app/api/v1/endpoints/
├── documents.py                     # API загрузки документов
├── chats.py                         # API чатов
└── bots.py                          # API ботов

backend/worker.py                    # Entry point для запуска worker
```

---

**Статус:** ✅ Готово к интеграционному тестированию

**Следующий шаг:** Фаза 3 (Frontend) — Web Component + Admin Panel
