"""
RAGAS (Retrieval-Augmented Generation Assessment) метрики
Оценка качества RAG системы
"""

from dataclasses import dataclass
from typing import List, Optional

import structlog

from app.core.config import settings
from app.db.models import Feedback, Message

logger = structlog.get_logger()


@dataclass
class RAGASMetrics:
    """RAGAS метрики качества"""
    faithfulness: float  # Насколько ответ соответствует контексту (0-1)
    answer_relevance: float  # Релевантность ответа вопросу (0-1)
    context_precision: float  # Точность использованного контекста (0-1)
    context_recall: float  # Полнота контекста (0-1)


class RAGASService:
    """Сервис для расчёта RAGAS метрик"""

    def __init__(self):
        pass

    async def calculate_faithfulness(
        self,
        answer: str,
        contexts: List[str]
    ) -> float:
        """
        Faithfulness: проверка, что ответ основан только на предоставленном контексте
        Упрощённая реализация - проверка пересечения ключевых слов
        """
        if not contexts:
            return 0.0

        # Нормализация
        answer_lower = answer.lower()
        context_combined = " ".join(contexts).lower()

        # Извлечение ключевых слов из ответа (без стоп-слов)
        stop_words = {"the", "a", "an", "is", "are", "was", "were", "be", "been",
                      "being", "have", "has", "had", "do", "does", "did", "will",
                      "would", "could", "should", "may", "might", "must", "shall",
                      "can", "need", "dare", "ought", "used", "to", "of", "in",
                      "for", "on", "with", "at", "by", "from", "as", "into",
                      "through", "during", "before", "after", "above", "below",
                      "between", "under", "again", "further", "then", "once",
                      "here", "there", "when", "where", "why", "how", "all",
                      "each", "few", "more", "most", "other", "some", "such",
                      "no", "nor", "not", "only", "own", "same", "so", "than",
                      "too", "very", "just", "and", "but", "if", "or", "because",
                      "until", "while", "what", "which", "who", "whom", "this",
                      "that", "these", "those", "am", "it", "its", "they", "them",
                      "their", "we", "our", "you", "your", "he", "him", "his",
                      "she", "her", "hers", "i", "me", "my", "myself", "we",
                      "our", "ours", "ourselves", "you", "your", "yours", "yourself",
                      "yourselves", "he", "him", "his", "himself", "she", "her",
                      "hers", "herself", "it", "its", "itself", "they", "them",
                      "their", "theirs", "themselves", "what", "which", "who",
                      "whom", "whose", "this", "that", "these", "those", "am",
                      "is", "are", "was", "were", "be", "been", "being", "have",
                      "has", "had", "having", "do", "does", "did", "doing",
                      "a", "an", "the", "and", "but", "if", "or", "because",
                      "as", "until", "while", "of", "at", "by", "for", "with",
                      "through", "during", "before", "after", "above", "below",
                      "up", "down", "in", "out", "on", "off", "over", "under",
                      "again", "further", "then", "once", "here", "there", "when",
                      "where", "why", "how", "all", "any", "both", "each", "few",
                      "more", "most", "other", "some", "such", "no", "nor", "not",
                      "only", "own", "same", "so", "than", "too", "very", "s",
                      "t", "can", "will", "just", "don", "should", "now"}

        answer_words = set(w for w in answer_lower.split() if len(w) > 3 and w not in stop_words)
        context_words = set(context_combined.split())

        if not answer_words:
            return 1.0  # Короткий ответ считаем faithful

        # Проверяем, какие слова из ответа есть в контексте
        words_in_context = answer_words.intersection(context_words)
        faithfulness = len(words_in_context) / len(answer_words)

        return min(faithfulness, 1.0)

    async def calculate_answer_relevance(
        self,
        question: str,
        answer: str
    ) -> float:
        """
        Answer Relevance: насколько ответ релевантен вопросу
        Упрощённая реализация - пересечение ключевых слов
        """
        question_lower = question.lower()
        answer_lower = answer.lower()

        # Извлечение ключевых слов
        stop_words = {"the", "a", "an", "is", "are", "was", "were", "be", "been",
                      "being", "have", "has", "had", "do", "does", "did", "will",
                      "would", "could", "should", "may", "might", "must", "shall",
                      "can", "need", "dare", "ought", "used", "to", "of", "in",
                      "for", "on", "with", "at", "by", "from", "as", "into"}

        question_words = set(w for w in question_lower.split() if len(w) > 3 and w not in stop_words)
        answer_words = set(w for w in answer_lower.split() if len(w) > 3 and w not in stop_words)

        if not question_words:
            return 0.5  # Нейтральная оценка для пустого вопроса

        # Релевантность = пересечение / слова вопроса
        intersection = question_words.intersection(answer_words)
        relevance = len(intersection) / len(question_words)

        return min(relevance * 1.5, 1.0)  # Умножаем на 1.5 для более мягкой оценки

    async def calculate_context_precision(
        self,
        contexts: List[str],
        relevant_contexts: Optional[List[str]] = None
    ) -> float:
        """
        Context Precision: какая доля использованного контекста была релевантна
        Без ground truth используем эвристику
        """
        if not contexts:
            return 0.0

        if relevant_contexts:
            # Если есть ground truth - сравниваем
            matches = sum(1 for ctx in contexts if any(rc in ctx for rc in relevant_contexts))
            return matches / len(contexts)

        # Эвристика: предполагаем, что все чанки релевантны (поскольку они отобраны по similarity)
        return 0.85

    async def calculate_metrics(
        self,
        question: str,
        answer: str,
        contexts: List[str]
    ) -> RAGASMetrics:
        """Расчёт всех RAGAS метрик"""

        faithfulness = await self.calculate_faithfulness(answer, contexts)
        answer_relevance = await self.calculate_answer_relevance(question, answer)
        context_precision = await self.calculate_context_precision(contexts)
        context_recall = 0.85  # Заглушка - требует ground truth

        metrics = RAGASMetrics(
            faithfulness=round(faithfulness, 2),
            answer_relevance=round(answer_relevance, 2),
            context_precision=round(context_precision, 2),
            context_recall=round(context_recall, 2)
        )

        logger.info(
            "ragas.metrics_calculated",
            faithfulness=metrics.faithfulness,
            answer_relevance=metrics.answer_relevance,
            context_precision=metrics.context_precision
        )

        return metrics

    async def calculate_from_feedback(
        self,
        feedback_items: List[Feedback]
    ) -> dict:
        """
        Расчёт агрегированных метрик на основе пользовательского фидбэка
        """
        if not feedback_items:
            return {"average_score": 0, "positive_count": 0, "negative_count": 0}

        scores = [item.score for item in feedback_items]
        positive = sum(1 for s in scores if s > 0)
        negative = sum(1 for s in scores if s < 0)

        return {
            "average_score": round(sum(scores) / len(scores), 2),
            "positive_count": positive,
            "negative_count": negative,
            "total": len(scores)
        }


# Глобальный экземпляр
ragas_service = RAGASService()
