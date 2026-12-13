# Telegram Nexus Core 2.0 (TNC 2.0)

Мультитенантная SaaS-платформа для управления Telegram-ботами с ИИ-ядром (RAG).

## Быстрый старт

```bash
# Запуск в Docker
docker-compose up -d

# API будет доступно на http://localhost:8000
# Документация API: http://localhost:8000/docs
# Temporal UI: http://localhost:8080
# Admin panel: http://localhost:3000
```

## Структура проекта

```
tnc/
├── backend/           # FastAPI backend
│   ├── app/
│   │   ├── api/       # API endpoints
│   │   ├── core/      # Конфигурация и логирование
│   │   ├── db/        # Модели и сессии БД
│   │   ├── rag/       # RAG Engine
│   │   ├── services/  # Бизнес-логика
│   │   └── main.py    # Entry point
│   ├── tests/
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/
│   ├── admin/         # React SPA админ-панель
│   └── widget/        # Web Component виджет
├── infra/
│   ├── docker/
│   └── k8s/           # Kubernetes manifests
└── docker-compose.yml
```

## Технологический стек

- **Backend:** Python 3.12, FastAPI, SQLAlchemy 2.0
- **Database:** PostgreSQL 16 + pgvector
- **Cache/Queue:** Redis Streams
- **Workflows:** Temporal.io
- **Frontend:** React, Web Components
- **LLM:** OpenAI GPT-4o / Claude

## Разработка

### Локальный запуск (без Docker)

```bash
cd backend
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

### Тестирование

```bash
cd backend
pytest --cov=app --cov-report=html
```

## Environment Variables

| Переменная | Описание | Default |
|------------|----------|---------|
| DATABASE_URL | URL подключения к PostgreSQL | postgresql+asyncpg://tnc:tnc_dev@localhost:5432/tnc |
| REDIS_URL | URL подключения к Redis | redis://localhost:6379/0 |
| OPENAI_API_KEY | API ключ OpenAI | - |
| TELEGRAM_BOT_TOKEN | Токен Telegram бота (для тестов) | - |
| ENV | Окружение (development/production) | development |

## Лицензия

MIT
