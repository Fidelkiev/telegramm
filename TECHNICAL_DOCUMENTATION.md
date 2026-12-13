# TNC 2.0 - Техническая документация

## Сводка реализации

### Фаза 0: Инфраструктура и подготовка ✅

**Завершённые компоненты:**
- Монорепозиторий с Docker Compose для локальной разработки
- CI/CD pipeline (GitHub Actions)
- Alembic миграции БД
- Структура проекта с разделением по слоям

**Ключевые файлы:**
- `docker-compose.yml` — локальная разработка
- `.github/workflows/deploy.yml` — CI/CD
- `backend/alembic/` — миграции БД

### Фаза 1: Core Backend ✅

#### Gateway на FastAPI
- **Модуль:** `backend/app/api/v1/endpoints/webhooks.py`
- **Функции:**
  - Приём webhook от Telegram
  - Идемпотентность через Redis (SET NX по update_id)
  - Rate limiting per tenant (Token Bucket)
  - DLQ для необработанных сообщений

#### PostgreSQL 16 с RLS
- **Модели:** `backend/app/db/models.py`
- **Политики RLS:**
  ```sql
  CREATE POLICY tenant_isolation ON chats
  FOR ALL USING (tenant_id = current_setting('app.current_tenant')::UUID);
  ```
- **Шифрование:** AES-256-GCM через `backend/app/services/encryption_service.py`

#### Redis Streams
- **Модуль:** `backend/app/services/redis_service.py`
- **Функции:**
  - Публикация сообщений в tenant-specific streams
  - Consumer groups для обработки
  - DLQ с причинами ошибок
  - Rate limiting с sliding window

#### Circuit Breaker & Graceful Shutdown
- **Модуль:** `backend/app/core/circuit_breaker.py`
- **Настройки:**
  - failure_threshold: 5
  - recovery_timeout: 30s
  - half_open_max_calls: 3

#### LLM Integration
- **Модуль:** `backend/app/services/llm_service.py`
- **Провайдеры:** OpenAI GPT-4o, Claude 3.5 Sonnet
- **Fallback:** Переключение при ошибках API

### Фаза 2: RAG Engine ✅

#### Document Processing
- **Модуль:** `backend/app/services/document_processing_service.py`
- **Pipeline:**
  ```
  PDF/TXT → Извлечение текста (PyMuPDF) → Chunking (1000 chars, overlap 200) 
  → Эмбеддинги (384-dim) → Сохранение в БД
  ```

#### Semantic Cache
- **Модуль:** `backend/app/services/rag_service.py`
- **Уровни:**
  - **L1:** Exact-match по нормализованному запросу
  - **L2:** Cosine similarity ≥ 0.86
  - **TTL:** 24 часа

#### Intent Classification
- **Модуль:** `backend/app/services/intent_service.py`
- **Интенты:**
  - `question` — вопрос по базе знаний
  - `order` — заказ/заявка
  - `complaint` — жалоба (→ fallback)
  - `greeting` — приветствие
  - `operator` — запрос оператора (→ fallback)
  - `other` — прочее

#### Fallback & Operator Handoff
- **Триггеры:**
  - Confidence < 0.6
  - Интент = complaint/operator
  - 3 неудачных попытки ответа
- **Реализация:** `backend/app/services/message_processor.py`
- **Таблица:** `operator_sessions`

#### Temporal Workflows
- **Модули:** 
  - `backend/app/temporal/workflows.py` — Order Saga
  - `backend/app/temporal/activities.py` — шаги workflow
  - `backend/worker.py` — entry point

#### RAGAS Metrics
- **Модуль:** `backend/app/services/ragas_service.py`
- **Метрики:**
  - Faithfulness ≥ 0.80 (target)
  - Answer Relevance ≥ 0.75 (target)
  - Context Precision ≥ 0.70 (target)

### Фаза 3: Frontend ✅

#### Web Component Widget
- **Модуль:** `frontend/widget/src/tnc-widget.ts`
- **Технологии:** Vanilla TypeScript, Shadow DOM
- **Функции:**
  - Изоляция стилей через Shadow DOM
  - Inline keyboards (👍/👎)
  - Telegram WebApp интеграция
  - Configurable через data-атрибуты

**Использование:**
```html
<tnc-chat-widget
  bot-id="your-bot-id"
  api-url="https://api.tnc.app"
  position="bottom-right"
  primary-color="#0088cc"
></tnc-chat-widget>
```

#### TWA Авторизация
- **Модуль:** `backend/app/services/twa_service.py`
- **Алгоритм валидации initData:**
  1. Парсинг query string
  2. Проверка auth_date (< 24 часов)
  3. Формирование data_check_string
  4. HMAC-SHA256 с секретом из Bot Token
  5. Сравнение хешей

- **Endpoints:**
  - `POST /api/v1/twa/auth` — авторизация
  - `GET /api/v1/twa/chats` — история чатов
  - `POST /api/v1/twa/feedback` — обратная связь

#### React Admin Panel
- **Модуль:** `frontend/admin/`
- **Страницы:**
  - Dashboard — метрики и активность
  - Bots — управление ботами
  - Documents — база знаний
  - Chats — история чатов
  - Analytics — статистика и графики
  - Settings — настройки

- **Технологии:**
  - React 18 + TypeScript
  - TanStack Query для API
  - Zustand для state management
  - Recharts для графиков
  - Vite для сборки

## Архитектура системы

```
┌─────────────────────────────────────────────────────────────────┐
│                         Клиенты                                  │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐           │
│  │  Telegram    │  │  Web Widget  │  │  TWA (TG)    │           │
│  │    Bot       │  │  (Shadow DOM)│  │              │           │
│  └──────┬───────┘  └──────┬──────┘  └──────┬──────┘           │
└─────────┼────────────────┼────────────────┼──────────────────┘
          │                │                │
          ▼                ▼                ▼
┌─────────────────────────────────────────────────────────────────┐
│                        Gateway (FastAPI)                         │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐           │
│  │   Webhooks   │  │    TWA API   │  │   Admin API  │           │
│  │   /telegram  │  │   /twa/*     │  │   /admin/*   │           │
│  └──────┬───────┘  └──────┬──────┘  └──────┬──────┘           │
└─────────┼────────────────┼────────────────┼──────────────────┘
          │                │                │
          ▼                ▼                ▼
┌─────────────────────────────────────────────────────────────────┐
│                      Redis Streams                               │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐           │
│  │messages:{t1} │  │messages:{t2} │  │     DLQ      │           │
│  │  (tenant 1)  │  │  (tenant 2) │  │              │           │
│  └──────┬───────┘  └──────┬──────┘  └──────────────┘           │
└─────────┼────────────────┼──────────────────────────────────────┘
          │                │
          ▼                ▼
┌─────────────────────────────────────────────────────────────────┐
│                     Worker (Message Processor)                  │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐           │
│  │   Intent     │  │     RAG      │  │   Telegram   │           │
│  │Classification│  │   Pipeline   │  │     API      │           │
│  └──────────────┘  └──────┬──────┘  └──────────────┘           │
│                           │                                      │
│                    ┌──────┴──────┐                              │
│                    │  LLM Cache  │                              │
│                    │  L1 / L2    │                              │
│                    └─────────────┘                              │
└─────────────────────────────────────────────────────────────────┘
          │
          ▼
┌─────────────────────────────────────────────────────────────────┐
│                      PostgreSQL 16 + pgvector                     │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐           │
│  │    Chats     │  │   Messages   │  │    Chunks    │           │
│  │              │  │              │  │  (embeddings)  │           │
│  └──────────────┘  └──────────────┘  └──────────────┘           │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐           │
│  │     Bots     │  │  Documents   │  │Usage Events  │           │
│  │              │  │              │  │  (billing)    │           │
│  └──────────────┘  └──────────────┘  └──────────────┘           │
└─────────────────────────────────────────────────────────────────┘
```

## API Endpoints

### Webhooks
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/v1/webhooks/telegram/{token}` | Приём сообщений от Telegram |

### Bots
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/v1/bots/` | Создание бота |
| GET | `/api/v1/bots/` | Список ботов |
| GET | `/api/v1/bots/{id}` | Детали бота |
| PATCH | `/api/v1/bots/{id}` | Обновление бота |
| DELETE | `/api/v1/bots/{id}` | Деактивация бота |
| POST | `/api/v1/bots/{id}/rotate-token` | Ротация токена |

### Documents
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/v1/documents/upload` | Загрузка документа |
| GET | `/api/v1/documents/` | Список документов |
| GET | `/api/v1/documents/{id}/chunks` | Чанки документа |
| DELETE | `/api/v1/documents/{id}` | Удаление документа |

### Chats
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/v1/chats/` | Список чатов |
| GET | `/api/v1/chats/{id}/messages` | Сообщения чата |
| POST | `/api/v1/chats/{id}/messages` | Отправка сообщения |
| POST | `/api/v1/chats/{id}/handoff` | Передача оператору |

### TWA
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/v1/twa/auth` | Авторизация через initData |
| GET | `/api/v1/twa/chats` | История чатов |
| POST | `/api/v1/twa/feedback` | Обратная связь |
| POST | `/api/v1/twa/operator-request` | Запрос оператора |

## Модели данных

### Core Tables
```sql
-- Тенанты
CREATE TABLE tenants (
    id UUID PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    settings JSONB DEFAULT '{}',
    created_at TIMESTAMP DEFAULT NOW()
);

-- Боты
CREATE TABLE bots (
    id UUID PRIMARY KEY,
    tenant_id UUID REFERENCES tenants(id),
    name VARCHAR(255),
    encrypted_token TEXT NOT NULL,
    webhook_url TEXT,
    status VARCHAR(50) DEFAULT 'active',
    settings JSONB DEFAULT '{}',
    created_at TIMESTAMP DEFAULT NOW()
);

-- Чаты
CREATE TABLE chats (
    id UUID PRIMARY KEY,
    tenant_id UUID REFERENCES tenants(id),
    bot_id UUID REFERENCES bots(id),
    telegram_chat_id BIGINT,
    status VARCHAR(50) DEFAULT 'active',
    user_data JSONB DEFAULT '{}',
    last_message TEXT,
    updated_at TIMESTAMP DEFAULT NOW()
);

-- Сообщения
CREATE TABLE messages (
    id UUID PRIMARY KEY,
    chat_id UUID REFERENCES chats(id),
    tenant_id UUID REFERENCES tenants(id),
    role VARCHAR(50) NOT NULL, -- 'user', 'assistant', 'operator'
    content TEXT NOT NULL,
    model VARCHAR(100),
    intent_type VARCHAR(50),
    confidence FLOAT,
    metadata JSONB DEFAULT '{}',
    created_at TIMESTAMP DEFAULT NOW()
);

-- Документы
CREATE TABLE documents (
    id UUID PRIMARY KEY,
    tenant_id UUID REFERENCES tenants(id),
    filename VARCHAR(255),
    file_size INTEGER,
    mime_type VARCHAR(100),
    status VARCHAR(50) DEFAULT 'processing',
    chunk_count INTEGER DEFAULT 0,
    metadata JSONB DEFAULT '{}',
    created_at TIMESTAMP DEFAULT NOW()
);

-- Чанки (векторы)
CREATE TABLE chunks (
    id UUID PRIMARY KEY,
    document_id UUID REFERENCES documents(id),
    tenant_id UUID REFERENCES tenants(id),
    content TEXT NOT NULL,
    embedding vector(384),
    chunk_index INTEGER,
    token_count INTEGER,
    metadata JSONB DEFAULT '{}'
);

-- Фидбэк
CREATE TABLE feedback (
    id UUID PRIMARY KEY,
    message_id UUID REFERENCES messages(id),
    tenant_id UUID REFERENCES tenants(id),
    score INTEGER CHECK (score BETWEEN -1 AND 1),
    comment TEXT,
    created_at TIMESTAMP DEFAULT NOW()
);

-- Сессии операторов
CREATE TABLE operator_sessions (
    id UUID PRIMARY KEY,
    chat_id UUID REFERENCES chats(id),
    tenant_id UUID REFERENCES tenants(id),
    operator_id UUID REFERENCES users(id),
    status VARCHAR(50) DEFAULT 'pending',
    context JSONB DEFAULT '{}',
    started_at TIMESTAMP,
    ended_at TIMESTAMP
);

-- Использование (биллинг)
CREATE TABLE usage_events (
    id UUID PRIMARY KEY,
    tenant_id UUID REFERENCES tenants(id),
    bot_id UUID REFERENCES bots(id),
    event_type VARCHAR(50) NOT NULL,
    tokens_in INTEGER DEFAULT 0,
    tokens_out INTEGER DEFAULT 0,
    cost_usd DECIMAL(10, 6),
    model VARCHAR(100),
    created_at TIMESTAMP DEFAULT NOW()
);
```

## Конфигурация

### Environment Variables
```bash
# Database
DATABASE_URL=postgresql+asyncpg://user:pass@localhost:5432/tnc

# Redis
REDIS_URL=redis://localhost:6379/0

# LLM APIs
OPENAI_API_KEY=sk-...
ANTHROPIC_API_KEY=sk-ant-...

# Telegram
TELEGRAM_BOT_TOKEN=123456:ABC-DEF...
TELEGRAM_WEBHOOK_SECRET=random-secret-string

# Encryption
ENCRYPTION_KEY=base64-encoded-32-byte-key

# Temporal
TEMPORAL_HOST=localhost:7233

# Application
ENV=development
LOG_LEVEL=INFO
RATE_LIMIT_DEFAULT_RPS=10
```

## Деплой

### Docker Compose (локально)
```bash
docker-compose up -d
```

### Kubernetes
```bash
kubectl apply -f infra/k8s/
```

### Мониторинг
- Prometheus: `http://localhost:9090`
- Grafana: `http://localhost:3001`
- Temporal UI: `http://localhost:8080`

## Тестирование

### Unit Tests
```bash
cd backend
pytest app/tests/ -v --cov=app
```

### Интеграционные тесты
```bash
pytest app/tests/integration/ -v
```

### Load Testing
```bash
locust -f load_tests/locustfile.py --host=http://localhost:8000
```

## Безопасность

- ✅ Шифрование токенов ботов (AES-256-GCM)
- ✅ RLS политики для tenant isolation
- ✅ Rate limiting per tenant
- ✅ Input validation через Pydantic
- ✅ SQL injection protection (SQLAlchemy ORM)
- ✅ CORS настройки
- ✅ Webhook secret verification

## Производительность

- ✅ Async/await throughout
- ✅ Connection pooling (DB, Redis)
- ✅ Semantic caching (L1/L2)
- ✅ Redis Streams для очередей
- ✅ Horizontal scaling ready (K8s HPA)

## Roadmap

### Phase 4 (Инфраструктура)
- [x] Kubernetes manifests
- [x] CI/CD pipeline
- [x] Monitoring (Prometheus/Grafana)
- [ ] Multi-region deployment
- [ ] CDN для статики

### Future Enhancements
- [ ] Voice message support
- [ ] Multi-language RAG
- [ ] Advanced analytics (funnels, cohorts)
- [ ] AI-powered operator assist
- [ ] Custom AI model fine-tuning

---

**Версия:** 2.0.0  
**Дата документации:** 15.04.2026  
**Статус:** Фазы 0-3 завершены, готово к production deployment
