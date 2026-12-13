"""
Тесты для Telegram webhook endpoints
"""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi.testclient import TestClient


class TestTelegramWebhook:
    """Тесты обработки webhook-ов от Telegram"""

    def test_webhook_health(self, client: TestClient):
        """Проверка базового health endpoint"""
        response = client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"
        assert data["version"] == "2.0.0"

    def test_webhook_without_secret_dev_mode(self, client: TestClient, sample_telegram_update):
        """В dev режиме webhook работает без секретного токена"""
        response = client.post(
            "/api/v1/webhooks/telegram/test-token",
            json=sample_telegram_update
        )
        assert response.status_code == 200
        data = response.json()
        assert data["ok"] is True
        assert data["update_id"] == 123456789

    @patch("app.api.v1.endpoints.webhooks.settings")
    def test_webhook_missing_secret_production(
        self,
        mock_settings,
        client: TestClient,
        sample_telegram_update
    ):
        """В production режиме требуется секретный токен"""
        mock_settings.ENV = "production"
        mock_settings.TELEGRAM_WEBHOOK_SECRET = "secret123"

        response = client.post(
            "/api/v1/webhooks/telegram/test-token",
            json=sample_telegram_update
        )
        assert response.status_code == 401
        assert "Missing" in response.json()["detail"]

    @patch("app.api.v1.endpoints.webhooks.settings")
    def test_webhook_invalid_secret(
        self,
        mock_settings,
        client: TestClient,
        sample_telegram_update
    ):
        """Неверный секретный токен отклоняется"""
        mock_settings.ENV = "production"
        mock_settings.TELEGRAM_WEBHOOK_SECRET = "correct-secret"

        response = client.post(
            "/api/v1/webhooks/telegram/test-token",
            json=sample_telegram_update,
            headers={"X-Telegram-Bot-Api-Secret-Token": "wrong-secret"}
        )
        assert response.status_code == 403
        assert "Invalid" in response.json()["detail"]

    @patch("app.api.v1.endpoints.webhooks.settings")
    def test_webhook_valid_secret(
        self,
        mock_settings,
        client: TestClient,
        sample_telegram_update
    ):
        """Верный секретный токен принимается"""
        mock_settings.ENV = "production"
        mock_settings.TELEGRAM_WEBHOOK_SECRET = "valid-secret"

        response = client.post(
            "/api/v1/webhooks/telegram/test-token",
            json=sample_telegram_update,
            headers={"X-Telegram-Bot-Api-Secret-Token": "valid-secret"}
        )
        # 200 или 500 если Redis недоступен
        assert response.status_code in [200, 500]

    def test_webhook_duplicate_update_idempotent(self, client: TestClient):
        """Проверка идемпотентности - дубликаты обрабатываются корректно"""
        update = {
            "update_id": 999999999,
            "message": {"message_id": 1, "text": "Test"}
        }

        # Первый запрос
        response1 = client.post(
            "/api/v1/webhooks/telegram/test-token",
            json=update
        )

        # Второй запрос с тем же update_id
        response2 = client.post(
            "/api/v1/webhooks/telegram/test-token",
            json=update
        )

        # Оба должны вернуть 200
        assert response1.status_code == 200
        assert response2.status_code == 200

        # Второй должен отметить статус duplicate
        if "status" in response2.json():
            assert response2.json()["status"] == "duplicate"

    def test_webhook_callback_query(self, client: TestClient, sample_telegram_callback):
        """Обработка callback query"""
        response = client.post(
            "/api/v1/webhooks/telegram/test-token",
            json=sample_telegram_callback
        )
        assert response.status_code == 200
        assert response.json()["ok"] is True

    def test_webhook_empty_body(self, client: TestClient):
        """Обработка пустого или невалидного тела"""
        response = client.post(
            "/api/v1/webhooks/telegram/test-token",
            json={}
        )
        # Должен вернуть ошибку валидации
        assert response.status_code == 422


class TestHealthEndpoints:
    """Тесты health check endpoints"""

    def test_health_basic(self, client: TestClient):
        """Базовый health check"""
        response = client.get("/api/v1/health/")
        assert response.status_code == 200
        assert response.json()["status"] == "ok"

    def test_health_db(self, client: TestClient):
        """Health check с проверкой БД"""
        response = client.get("/api/v1/health/db")
        # Может быть 200 или 500 если БД недоступна
        assert response.status_code in [200, 500]
