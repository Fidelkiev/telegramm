"""
Сервис для работы с LLM (OpenAI, Anthropic Claude)
С поддержкой Circuit Breaker, retry, tracking токенов
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import AsyncGenerator, Optional

import openai
import structlog
import tiktoken
from anthropic import AsyncAnthropic
from tenacity import retry, stop_after_attempt, wait_exponential

from app.core.config import settings
from app.core.resilience import llm_circuit_breaker

logger = structlog.get_logger()


@dataclass
class LLMResponse:
    """Стандартизированный ответ от LLM"""
    content: str
    model: str
    tokens_in: int
    tokens_out: int
    cost_usd: float
    finish_reason: Optional[str] = None
    confidence: Optional[float] = None


@dataclass
class LLMRequest:
    """Запрос к LLM"""
    messages: list[dict]  # [{"role": "system/user/assistant", "content": "..."}]
    temperature: float = 0.7
    max_tokens: int = 1000
    model: Optional[str] = None


class LLMProvider(ABC):
    """Абстрактный интерфейс для LLM провайдеров"""

    @abstractmethod
    async def complete(self, request: LLMRequest) -> LLMResponse:
        """Получить завершение от LLM"""
        pass

    @abstractmethod
    async def complete_stream(self, request: LLMRequest) -> AsyncGenerator[str, None]:
        """Потоковое получение ответа"""
        pass


class OpenAIProvider(LLMProvider):
    """OpenAI GPT-4 / GPT-4o / GPT-4o-mini провайдер"""

    # Цены за 1K токенов (input/output) - актуальные на 2024
    PRICING = {
        "gpt-4o": {"input": 0.005, "output": 0.015},
        "gpt-4o-mini": {"input": 0.00015, "output": 0.0006},
        "gpt-4-turbo": {"input": 0.01, "output": 0.03},
    }

    def __init__(self):
        self.client = openai.AsyncOpenAI(
            api_key=settings.OPENAI_API_KEY,
            timeout=settings.LLM_TIMEOUT_SECONDS
        )
        self.default_model = settings.DEFAULT_LLM_MODEL

    def _calculate_cost(self, model: str, tokens_in: int, tokens_out: int) -> float:
        """Расчёт стоимости запроса в USD"""
        pricing = self.PRICING.get(model, self.PRICING["gpt-4o-mini"])
        cost = (tokens_in / 1000 * pricing["input"] +
                tokens_out / 1000 * pricing["output"])
        return round(cost, 6)

    def _count_tokens(self, messages: list[dict], model: str) -> int:
        """Подсчёт токенов в сообщениях"""
        try:
            encoding = tiktoken.encoding_for_model(model)
        except KeyError:
            encoding = tiktoken.get_encoding("cl100k_base")

        num_tokens = 0
        for message in messages:
            num_tokens += 4  # every message follows <im_start>{role/name}\n{content}<im_end>\n
            for key, value in message.items():
                if isinstance(value, str):
                    num_tokens += len(encoding.encode(value))
                if key == "name":
                    num_tokens -= 1

        num_tokens += 2  # every reply is primed with <im_start>assistant
        return num_tokens

    @llm_circuit_breaker(failure_threshold=5, recovery_timeout=60)
    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=1, max=10))
    async def complete(self, request: LLMRequest) -> LLMResponse:
        """Получить ответ от OpenAI"""
        model = request.model or self.default_model

        logger.info(
            "llm.openai.request",
            model=model,
            message_count=len(request.messages)
        )

        try:
            response = await self.client.chat.completions.create(
                model=model,
                messages=request.messages,
                temperature=request.temperature,
                max_tokens=request.max_tokens
            )

            content = response.choices[0].message.content
            tokens_in = response.usage.prompt_tokens
            tokens_out = response.usage.completion_tokens
            cost = self._calculate_cost(model, tokens_in, tokens_out)

            logger.info(
                "llm.openai.response",
                model=model,
                tokens_in=tokens_in,
                tokens_out=tokens_out,
                cost_usd=cost
            )

            return LLMResponse(
                content=content,
                model=model,
                tokens_in=tokens_in,
                tokens_out=tokens_out,
                cost_usd=cost,
                finish_reason=response.choices[0].finish_reason
            )

        except openai.RateLimitError as e:
            logger.error("llm.openai.rate_limit", error=str(e))
            raise
        except openai.APIError as e:
            logger.error("llm.openai.api_error", error=str(e))
            raise

    async def complete_stream(self, request: LLMRequest) -> AsyncGenerator[str, None]:
        """Потоковый ответ от OpenAI"""
        model = request.model or self.default_model

        stream = await self.client.chat.completions.create(
            model=model,
            messages=request.messages,
            temperature=request.temperature,
            max_tokens=request.max_tokens,
            stream=True
        )

        async for chunk in stream:
            if chunk.choices[0].delta.content:
                yield chunk.choices[0].delta.content


class AnthropicProvider(LLMProvider):
    """Anthropic Claude провайдер"""

    PRICING = {
        "claude-3-5-sonnet-20241022": {"input": 0.003, "output": 0.015},
        "claude-3-haiku-20240307": {"input": 0.00025, "output": 0.00125},
    }

    def __init__(self):
        self.client = AsyncAnthropic(
            api_key=settings.ANTHROPIC_API_KEY,
            timeout=settings.LLM_TIMEOUT_SECONDS
        )
        self.default_model = "claude-3-5-sonnet-20241022"

    def _calculate_cost(self, model: str, tokens_in: int, tokens_out: int) -> float:
        pricing = self.PRICING.get(model, self.PRICING["claude-3-haiku-20240307"])
        cost = (tokens_in / 1000 * pricing["input"] +
                tokens_out / 1000 * pricing["output"])
        return round(cost, 6)

    @llm_circuit_breaker(failure_threshold=5, recovery_timeout=60)
    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=1, max=10))
    async def complete(self, request: LLMRequest) -> LLMResponse:
        """Получить ответ от Claude"""
        model = request.model or self.default_model

        # Конвертируем формат сообщений OpenAI в формат Claude
        system_msg = ""
        messages = []

        for msg in request.messages:
            if msg["role"] == "system":
                system_msg = msg["content"]
            else:
                messages.append({
                    "role": msg["role"],
                    "content": msg["content"]
                })

        logger.info(
            "llm.anthropic.request",
            model=model,
            message_count=len(messages)
        )

        try:
            response = await self.client.messages.create(
                model=model,
                max_tokens=request.max_tokens,
                temperature=request.temperature,
                system=system_msg if system_msg else None,
                messages=messages
            )

            content = response.content[0].text
            tokens_in = response.usage.input_tokens
            tokens_out = response.usage.output_tokens
            cost = self._calculate_cost(model, tokens_in, tokens_out)

            logger.info(
                "llm.anthropic.response",
                model=model,
                tokens_in=tokens_in,
                tokens_out=tokens_out,
                cost_usd=cost
            )

            return LLMResponse(
                content=content,
                model=model,
                tokens_in=tokens_in,
                tokens_out=tokens_out,
                cost_usd=cost,
                finish_reason=response.stop_reason
            )

        except Exception as e:
            logger.error("llm.anthropic.error", error=str(e))
            raise

    async def complete_stream(self, request: LLMRequest) -> AsyncGenerator[str, None]:
        """Потоковый ответ от Claude"""
        model = request.model or self.default_model

        # Конвертация сообщений
        system_msg = ""
        messages = []
        for msg in request.messages:
            if msg["role"] == "system":
                system_msg = msg["content"]
            else:
                messages.append({"role": msg["role"], "content": msg["content"]})

        stream = await self.client.messages.create(
            model=model,
            max_tokens=request.max_tokens,
            temperature=request.temperature,
            system=system_msg if system_msg else None,
            messages=messages,
            stream=True
        )

        async for chunk in stream:
            if chunk.type == "content_block_delta":
                yield chunk.delta.text


class LLMService:
    """
    Основной сервис для работы с LLM.
    Выбирает провайдер на основе конфигурации и доступности.
    """

    def __init__(self):
        self._providers: dict[str, LLMProvider] = {}

        if settings.OPENAI_API_KEY:
            self._providers["openai"] = OpenAIProvider()

        if settings.ANTHROPIC_API_KEY:
            self._providers["anthropic"] = AnthropicProvider()

        self._default_provider = (
            "openai" if "openai" in self._providers
            else "anthropic" if "anthropic" in self._providers
            else None
        )

    @property
    def available_providers(self) -> list[str]:
        """Список доступных провайдеров"""
        return list(self._providers.keys())

    def _get_provider(self, preferred: Optional[str] = None) -> LLMProvider:
        """Получить провайдер по предпочтению или дефолтный"""
        if preferred and preferred in self._providers:
            return self._providers[preferred]

        if self._default_provider:
            return self._providers[self._default_provider]

        raise RuntimeError("No LLM providers configured. Set OPENAI_API_KEY or ANTHROPIC_API_KEY.")

    async def complete(
        self,
        request: LLMRequest,
        provider: Optional[str] = None
    ) -> LLMResponse:
        """Получить ответ от LLM"""
        llm_provider = self._get_provider(provider)
        return await llm_provider.complete(request)

    async def complete_stream(
        self,
        request: LLMRequest,
        provider: Optional[str] = None
    ) -> AsyncGenerator[str, None]:
        """Потоковый ответ от LLM"""
        llm_provider = self._get_provider(provider)
        async for chunk in llm_provider.complete_stream(request):
            yield chunk


# Глобальный экземпляр
llm_service = LLMService()

