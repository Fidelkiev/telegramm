"""
Pytest fixtures для тестирования TNC
"""

import asyncio
from typing import AsyncGenerator, Generator

import pytest
import pytest_asyncio
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker

from app.db.models import Base
from app.main import app

# Тестовая БД в памяти (SQLite) для юнит-тестов
TEST_DATABASE_URL = "sqlite+aiosqlite:///:memory:"


@pytest.fixture(scope="session")
def event_loop() -> Generator[asyncio.AbstractEventLoop, None, None]:
    """Создание event loop для сессии тестов"""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest_asyncio.fixture(scope="session")
async def test_engine():
    """Создание тестового движка БД"""
    engine = create_async_engine(
        TEST_DATABASE_URL,
        echo=False,
    )

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    yield engine

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)

    await engine.dispose()


@pytest_asyncio.fixture
async def test_session(test_engine) -> AsyncGenerator[AsyncSession, None]:
    """Создание тестовой сессии БД"""
    async_session = sessionmaker(
        test_engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autocommit=False,
        autoflush=False,
    )

    async with async_session() as session:
        yield session
        await session.rollback()


@pytest.fixture
def client() -> Generator[TestClient, None, None]:
    """FastAPI test client"""
    with TestClient(app) as c:
        yield c


@pytest.fixture
def sample_telegram_update():
    """Пример Telegram update для тестов"""
    return {
        "update_id": 123456789,
        "message": {
            "message_id": 1,
            "from": {
                "id": 987654321,
                "is_bot": False,
                "first_name": "Test",
                "username": "test_user"
            },
            "chat": {
                "id": 987654321,
                "first_name": "Test",
                "type": "private"
            },
            "date": 1234567890,
            "text": "Hello, bot!"
        }
    }


@pytest.fixture
def sample_telegram_callback():
    """Пример Telegram callback query для тестов"""
    return {
        "update_id": 123456790,
        "callback_query": {
            "id": "1234567890123456789",
            "from": {
                "id": 987654321,
                "is_bot": False,
                "first_name": "Test",
                "username": "test_user"
            },
            "message": {
                "message_id": 1,
                "chat": {
                    "id": 987654321,
                    "type": "private"
                },
                "text": "Test message"
            },
            "data": "test_callback"
        }
    }
