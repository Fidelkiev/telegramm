# Telegram Nexus Core 2.0 (TNC 2.0) - Project Summary

## Что реализовано

### ✅ Фаза 0: Фундамент (3 недели)
- [x] Монорепозиторий с Docker Compose для локальной разработки
- [x] CI/CD pipeline (GitHub Actions)
- [x] 3 ADR документа (Multitenancy, Redis Streams, Temporal)
- [x] Схема БД PostgreSQL 16 с RLS-политиками
- [x] Alembic миграции

### ✅ Фаза 1: Gateway (5 недель)
- [x] FastAPI приложение с вебхуками Telegram
- [x] Идемпотентность запросов (Redis SET NX)
- [x] Rate limiting (Token Bucket)
- [x] Шифрование токенов (AES-256-GCM + KMS)
- [x] Circuit Breaker + Graceful shutdown
- [x] Интеграция OpenAI / Claude API
- [x] Pytest с покрытием

### ✅ Фаза 2: RAG Engine (6 недель)
- [x] PDF/TXT chunking (PyMuPDF)
- [x] Эмбеддинги (sentence-transformers)
- [x] Векторный поиск pgvector (cosine similarity)
- [x] Semantic Cache L1/L2
- [x] Intent Classification
- [x] Fallback на оператора
- [x] RAGAS метрики
- [x] Temporal workflows (Saga pattern)

### ✅ Фаза 3: Frontend (5 недель)
- [x] Web Component виджет (Shadow DOM)
- [x] React Admin панель
- [x] Telegram Web Apps авторизация

### ✅ Фаза 4: Инфраструктура (6 недель)
- [x] Kubernetes манифесты
- [x] Prometheus + Grafana
- [x] GitHub Actions deploy workflow

## Структура проекта

```
tnc/
├── backend/                    # FastAPI + Python 3.12
│   ├── app/
│   │   ├── api/v1/endpoints/  # REST API
│   │   ├── core/              # Config, logging, resilience
│   │   ├── db/                # Models, migrations, session
│   │   ├── services/          # Business logic
│   │   │   ├── document_service.py      # PDF/TXT processing
│   │   │   ├── embedding_service.py     # Vector embeddings
│   │   │   ├── llm_service.py           # OpenAI/Claude
│   │   │   ├── rag_service.py           # RAG pipeline
│   │   │   ├── intent_service.py        # Intent classification
│   │   │   ├── ragas_service.py         # Quality metrics
│   │   │   ├── redis_service.py         # Cache, queues
│   │   │   └── encryption_service.py    # Token encryption
│   │   ├── temporal/            # Workflows & activities
│   │   └── main.py
│   ├── tests/
│   ├── requirements.txt
│   └── Dockerfile
├── frontend/
│   ├── admin/                 # React SPA
│   │   ├── src/
│   │   │   ├── components/
│   │   │   └── pages/         # Dashboard, Bots, Documents, Chats, Analytics, Settings
│   │   ├── package.json
│   │   └── Dockerfile
│   └── widget/                # Web Component
│       └── tnc-widget.js
├── infra/
│   ├── k8s/                   # Kubernetes manifests
│   └── monitoring/            # Prometheus, Grafana
├── docs/adr/                  # Architecture decisions
└── docker-compose.yml
```

## Быстрый старт

### 1. Локальная разработка (Docker Compose)

```bash
cd d:\федор\код\telegram service\tnc

# Копировать env файл
cp backend/.env.example backend/.env

# Запуск всех сервисов
docker-compose up -d

# API: http://localhost:8000
# Docs: http://localhost:8000/docs
# Admin: http://localhost:3000
# Temporal UI: http://localhost:8080
```

### 2. Установка зависимостей (для разработки без Docker)

```bash
# Backend
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt

# Frontend
cd frontend/admin
npm install
npm run dev
```

### 3. Применение миграций БД

```bash
cd backend
alembic upgrade head
```

### 4. Запуск тестов

```bash
cd backend
pytest --cov=app --cov-report=html
```

## API Endpoints

| Endpoint | Описание |
|----------|----------|
| `POST /api/v1/webhooks/telegram/{token}` | Webhook от Telegram |
| `GET /api/v1/health` | Health check |
| `POST /api/v1/bots/` | Создание бота |
| `POST /api/v1/documents/upload` | Загрузка документа |
| `POST /api/v1/chats/send` | Отправка сообщения |
| `POST /api/v1/twa/auth` | TWA авторизация |

## Ключевые технологии

- **Backend**: FastAPI, SQLAlchemy 2.0, asyncpg, Pydantic v2
- **Database**: PostgreSQL 16 + pgvector, Redis 7
- **AI/ML**: OpenAI GPT-4o, Claude, sentence-transformers
- **Workflows**: Temporal.io
- **Frontend**: React 18, TypeScript, Web Components
- **Infra**: Kubernetes, Prometheus, Grafana, Docker

## Архитектурные решения

1. **Мультитенантность**: PostgreSQL RLS (Row Level Security)
2. **Очереди**: Redis Streams (architectural шов для RabbitMQ)
3. **Кэш**: Двухуровневый (L1 exact-match, L2 semantic)
4. **Шифрование**: AES-256-GCM с ключами в KMS
5. **Resilience**: Circuit Breaker, Retry с exponential backoff

## Что требует доработки для Production

1. **Подключить реальные API ключи** в `.env`:
   - `OPENAI_API_KEY`
   - `ANTHROPIC_API_KEY`
   - `TELEGRAM_BOT_TOKEN`

2. **Настроить production БД**:
   - Managed PostgreSQL (AWS RDS, GCP Cloud SQL)
   - Managed Redis (AWS ElastiCache)

3. **Установить Kubernetes**:
   - Настроить ingress controller
   - Настроить cert-manager для TLS
   - Применить манифесты: `kubectl apply -f infra/k8s/`

4. **Настроить мониторинг**:
   - Установить Prometheus Operator
   - Импортировать Grafana dashboard

5. **Заполнить TODO** в коде:
   - Реализация API endpoints (сейчас заглушки)
   - Интеграция с платёжными системами
   - Полная реализация RAGAS пайплайна

## Следующие шаги (v2)

- [ ] Подключение Qdrant/Milvus для >10M чанков
- [ ] Citus шардирование для >500GB данных
- [ ] RabbitMQ для сложных routing сценариев
- [ ] HashiCorp Vault для ротации ключей
- [ ] Hybrid Search (BM25 + vector)
- [ ] КЭП / цифровая подпись документов
- [ ] 3D-визуализатор (при наличии бизнес-кейса)

## Лицензия

MIT License
