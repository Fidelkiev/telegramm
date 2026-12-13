"""
Сервис для классификации интентов (типов запросов пользователя)
"""

from dataclasses import dataclass
from enum import Enum
from typing import Optional

import structlog

from app.services.llm_service import LLMRequest, llm_service

logger = structlog.get_logger()


class IntentType(Enum):
    """Типы интентов"""
    QUESTION = "question"           # Вопрос по базе знаний
    ORDER = "order"                 # Заказ/заявка
    COMPLAINT = "complaint"         # Жалоба
    GREETING = "greeting"           # Приветствие
    FAREWELL = "farewell"           # Прощание
    OPERATOR_REQUEST = "operator"   # Запрос оператора
    OTHER = "other"                 # Прочее/неопределено


@dataclass
class IntentClassification:
    """Результат классификации интента"""
    intent: IntentType
    confidence: float
    raw_response: str


class IntentService:
    """Сервис классификации интентов"""

    CONFIDENCE_THRESHOLD = 0.6

    # Маппинг строковых ответов LLM в enum
    INTENT_MAPPING = {
        "question": IntentType.QUESTION,
        "order": IntentType.ORDER,
        "complaint": IntentType.COMPLAINT,
        "greeting": IntentType.GREETING,
        "farewell": IntentType.FAREWELL,
        "operator": IntentType.OPERATOR_REQUEST,
        "other": IntentType.OTHER,
    }

    async def classify(self, text: str) -> IntentClassification:
        """
        Классификация интента пользовательского сообщения
        Использует лёгкий LLM запрос для определения типа запроса
        """

        system_prompt = """You are an intent classifier for a customer support chatbot.
Classify the user's message into one of these categories:
- "question": Asking for information about products/services
- "order": Placing an order or making a request
- "complaint": Expressing dissatisfaction or problem
- "greeting": Saying hello or starting conversation
- "farewell": Saying goodbye or ending conversation
- "operator": Explicitly requesting human operator
- "other": Anything else not fitting above categories

Respond with ONLY the category name, nothing else."""

        request = LLMRequest(
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": f"Classify this message: \"{text}\""}
            ],
            temperature=0.0,  # Deterministic
            max_tokens=20,
            model="gpt-4o-mini"  # Используем дешёвую модель
        )

        try:
            response = await llm_service.complete(request)
            raw_intent = response.content.strip().lower()

            # Парсим ответ
            intent = self.INTENT_MAPPING.get(raw_intent, IntentType.OTHER)

            # Оценка confidence (упрощённая)
            # В реальности можно использовать probability от LLM
            confidence = 0.9 if intent != IntentType.OTHER else 0.5

            logger.info(
                "intent.classified",
                text_preview=text[:50],
                intent=intent.value,
                confidence=confidence
            )

            return IntentClassification(
                intent=intent,
                confidence=confidence,
                raw_response=raw_intent
            )

        except Exception as e:
            logger.error("intent.classification_failed", error=str(e), text_preview=text[:50])
            # Fallback на OTHER при ошибке
            return IntentClassification(
                intent=IntentType.OTHER,
                confidence=0.0,
                raw_response="error"
            )

    def should_fallback_to_operator(self, classification: IntentClassification) -> bool:
        """Определить, нужен ли fallback на оператора"""
        # Fallback при низкой уверенности
        if classification.confidence < self.CONFIDENCE_THRESHOLD:
            return True

        # Fallback для жалоб
        if classification.intent == IntentType.COMPLAINT:
            return True

        # Fallback при явном запросе
        if classification.intent == IntentType.OPERATOR_REQUEST:
            return True

        return False


# Глобальный экземпляр
intent_service = IntentService()
