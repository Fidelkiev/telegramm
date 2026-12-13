"""
Сервис для генерации эмбеддингов через sentence-transformers
"""

import hashlib
from typing import List, Optional

import numpy as np
import structlog
from sentence_transformers import SentenceTransformer

from app.core.config import settings

logger = structlog.get_logger()


class EmbeddingService:
    """Сервис для создания векторных эмбеддингов"""

    def __init__(self, model_name: Optional[str] = None):
        self.model_name = model_name or settings.EMBEDDING_MODEL
        self._model: Optional[SentenceTransformer] = None
        self._dimension = settings.EMBEDDING_DIMENSION

    def _load_model(self) -> SentenceTransformer:
        """Ленивая загрузка модели"""
        if self._model is None:
            logger.info("embedding.loading_model", model=self.model_name)
            self._model = SentenceTransformer(self.model_name)
            logger.info("embedding.model_loaded", model=self.model_name)
        return self._model

    async def embed(self, texts: List[str]) -> List[List[float]]:
        """
        Создание эмбеддингов для списка текстов

        Args:
            texts: Список текстов для эмбеддинга

        Returns:
            Список векторов (каждый вектор - список float)
        """
        if not texts:
            return []

        model = self._load_model()

        # Генерация эмбеддингов
        embeddings = model.encode(
            texts,
            convert_to_numpy=True,
            normalize_embeddings=True  # Нормализация для косинусной близости
        )

        # Конвертация в список
        return embeddings.tolist()

    async def embed_single(self, text: str) -> List[float]:
        """Создание эмбеддинга для одного текста"""
        result = await self.embed([text])
        return result[0] if result else []

    def get_embedding_hash(self, text: str) -> str:
        """Получить хэш текста для кэширования эмбеддингов"""
        return hashlib.sha256(text.encode()).hexdigest()[:16]

    def calculate_similarity(self, embedding1: List[float], embedding2: List[float]) -> float:
        """Вычисление косинусного сходства между двумя векторами"""
        vec1 = np.array(embedding1)
        vec2 = np.array(embedding2)

        # Нормализация
        vec1_norm = vec1 / np.linalg.norm(vec1)
        vec2_norm = vec2 / np.linalg.norm(vec2)

        # Косинусное сходство
        similarity = np.dot(vec1_norm, vec2_norm)
        return float(similarity)


# Глобальный экземпляр
embedding_service = EmbeddingService()
