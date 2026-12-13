"""
Паттерны устойчивости: Circuit Breaker, Retry, Timeout
"""

from functools import wraps
from typing import Any, Callable, TypeVar

from circuitbreaker import circuit
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from app.core.config import settings

T = TypeVar("T")


def llm_circuit_breaker(
    failure_threshold: int = 5,
    recovery_timeout: int = 60,
    expected_exception: type = Exception
):
    """
    Circuit Breaker для LLM API вызовов.

    Args:
        failure_threshold: Количество ошибок до открытия circuit
        recovery_timeout: Время в секундах до попытки восстановления
        expected_exception: Тип исключения для отслеживания
    """
    return circuit(
        failure_threshold=failure_threshold,
        recovery_timeout=recovery_timeout,
        expected_exception=expected_exception,
        name="llm_api"
    )


def llm_retry(
    max_attempts: int = 3,
    min_wait: int = 1,
    max_wait: int = 10
) -> Callable[[Callable[..., T]], Callable[..., T]]:
    """
    Retry decorator для LLM вызовов с exponential backoff.

    Args:
        max_attempts: Максимальное количество попыток
        min_wait: Минимальное время ожидания между попытками (сек)
        max_wait: Максимальное время ожидания между попытками (сек)
    """
    return retry(
        retry=retry_if_exception_type((TimeoutError, ConnectionError)),
        stop=stop_after_attempt(max_attempts),
        wait=wait_exponential(multiplier=1, min=min_wait, max=max_wait),
        reraise=True
    )


class GracefulShutdown:
    """
    Управление graceful shutdown для корректного завершения in-flight запросов.
    """

    def __init__(self, timeout_seconds: float = 30.0):
        self.timeout_seconds = timeout_seconds
        self._shutting_down = False

    @property
    def is_shutting_down(self) -> bool:
        return self._shutting_down

    def initiate_shutdown(self):
        """Инициировать процесс shutdown"""
        self._shutting_down = True

    def check_shutdown(self):
        """Проверить, не инициирован ли shutdown"""
        if self._shutting_down:
            raise ShutdownInProgress("Server is shutting down")


class ShutdownInProgress(Exception):
    """Исключение при попытке обработки запроса во время shutdown"""
    pass


# Глобальный экземпляр
graceful_shutdown = GracefulShutdown(timeout_seconds=30.0)
