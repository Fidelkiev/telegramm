"""
RAG Engine - Retrieval-Augmented Generation
Семантический поиск, кэширование, формирование контекста для LLM
"""

from dataclasses import dataclass
from typing import List, Optional, Tuple

import structlog
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.db.models import Chunk
from app.services.embedding_service import embedding_service
from app.services.llm_service import LLMRequest, llm_service
from app.services.redis_service import redis_service

logger = structlog.get_logger()


@dataclass
class RAGContext:
    """Контекст для RAG - найденные чанки + история"""
    chunks: List[str]
    similarities: List[float]
    total_tokens: int
    from_cache: bool = False
    cache_level: Optional[str] = None  # "l1", "l2", or None


@dataclass
class RAGResponse:
    """Ответ от RAG системы"""
    answer: str
    context: RAGContext
    model: str
    tokens_in: int
    tokens_out: int
    cost_usd: float
    confidence: Optional[float] = None
    intent_type: Optional[str] = None


class RAGService:
    """Основной сервис RAG"""

    def __init__(self):
        self.top_k = settings.RAG_TOP_K
        self.similarity_threshold = settings.RAG_SIMILARITY_THRESHOLD
        self.cache_ttl_hours = settings.SEMANTIC_CACHE_TTL_HOURS

    def _normalize_text(self, text: str) -> str:
        """Нормализация текста для кэша L1"""
        return text.lower().strip()

    async def _check_l1_cache(self, query: str, tenant_id: str) -> Optional[str]:
        """Проверка exact-match кэша"""
        normalized = self._normalize_text(query)
        return await redis_service.get_exact_cache(normalized, tenant_id)

    async def _check_l2_cache(self, query: str, tenant_id: str) -> Optional[str]:
        """Проверка semantic кэша по эмбеддингу"""
        # Генерируем эмбеддинг запроса
        embedding = await embedding_service.embed_single(query)
        embedding_hash = embedding_service.get_embedding_hash(query)

        # Ищем в кэше
        cached = await redis_service.get_semantic_cache(embedding_hash, tenant_id)
        if cached:
            return cached

        return None

    async def _semantic_search(
        self,
        query: str,
        tenant_id: str,
        db: AsyncSession,
        top_k: Optional[int] = None
    ) -> List[Tuple[Chunk, float]]:
        """
        Семантический поиск по чанкам через pgvector

        Returns:
            Список кортежей (chunk, similarity_score)
        """
        k = top_k or self.top_k

        # Генерация эмбеддинга запроса
        query_embedding = await embedding_service.embed_single(query)

        # Поиск через pgvector с использованием cosine similarity
        # Используем raw SQL для доступа к операторам pgvector
        sql = text("""
            SELECT c.id, c.content, c.document_id, c.chunk_index,
                   1 - (c.embedding <=> :query_embedding::vector) as similarity
            FROM chunks c
            WHERE c.tenant_id = :tenant_id
              AND c.embedding IS NOT NULL
            ORDER BY c.embedding <=> :query_embedding::vector
            LIMIT :top_k
        """)

        result = await db.execute(
            sql,
            {
                "query_embedding": str(query_embedding),
                "tenant_id": str(tenant_id),
                "top_k": k
            }
        )

        # Получаем полные объекты Chunk
        chunk_ids = [(row[0], row[1], row[4]) for row in result.fetchall()]

        if not chunk_ids:
            return []

        # Загружаем полные объекты
        chunks_result = []
        for chunk_id, content, similarity in chunk_ids:
            chunk = await db.get(Chunk, chunk_id)
            if chunk:
                chunk.content = content  # Обновляем контент
                chunks_result.append((chunk, similarity))

        logger.info(
            "rag.semantic_search",
            tenant_id=tenant_id,
            query_length=len(query),
            results_found=len(chunks_result),
            top_similarity=chunks_result[0][1] if chunks_result else 0
        )

        return chunks_result

    async def _build_context(
        self,
        query: str,
        search_results: List[Tuple[Chunk, float]],
        chat_history: Optional[List[dict]] = None
    ) -> RAGContext:
        """Построение контекста из найденных чанков"""
        chunks = []
        similarities = []
        total_tokens = 0

        for chunk, similarity in search_results:
            if similarity >= self.similarity_threshold:
                chunks.append(chunk.content)
                similarities.append(similarity)
                # Примерная оценка токенов
                total_tokens += len(chunk.content) // 4

        return RAGContext(
            chunks=chunks,
            similarities=similarities,
            total_tokens=total_tokens,
            from_cache=False,
            cache_level=None
        )

    async def _generate_answer(
        self,
        query: str,
        context: RAGContext,
        chat_history: Optional[List[dict]] = None
    ) -> RAGResponse:
        """Генерация ответа через LLM на основе контекста"""

        # Формируем промпт
        system_prompt = """You are a helpful assistant answering questions based on the provided context.
Answer based ONLY on the information in the context. If the answer is not in the context, say so clearly.
Be concise and direct."""

        # Контекст из найденных чанков
        context_text = "\n\n---\n\n".join(context.chunks)

        # История диалога (последние 5 сообщений)
        messages = [{"role": "system", "content": system_prompt}]

        if chat_history:
            for msg in chat_history[-5:]:
                messages.append({
                    "role": msg.get("role", "user"),
                    "content": msg.get("content", "")
                })

        # Добавляем контекст и вопрос
        messages.append({
            "role": "user",
            "content": f"Context:\n{context_text}\n\nQuestion: {query}"
        })

        # Вызов LLM
        request = LLMRequest(
            messages=messages,
            temperature=0.7,
            max_tokens=1000
        )

        llm_response = await llm_service.complete(request)

        return RAGResponse(
            answer=llm_response.content,
            context=context,
            model=llm_response.model,
            tokens_in=llm_response.tokens_in,
            tokens_out=llm_response.tokens_out,
            cost_usd=llm_response.cost_usd
        )

    async def query(
        self,
        query: str,
        tenant_id: str,
        db: AsyncSession,
        chat_history: Optional[List[dict]] = None
    ) -> RAGResponse:
        """
        Полный RAG pipeline:
        1. L1 exact-match cache
        2. L2 semantic cache
        3. Semantic search in pgvector
        4. LLM generation
        """

        # 1. Проверка L1 кэша (exact match)
        cached_l1 = await self._check_l1_cache(query, tenant_id)
        if cached_l1:
            logger.info("rag.l1_cache_hit", query_preview=query[:50])
            return RAGResponse(
                answer=cached_l1,
                context=RAGContext(
                    chunks=[],
                    similarities=[],
                    total_tokens=0,
                    from_cache=True,
                    cache_level="l1"
                ),
                model="cache",
                tokens_in=0,
                tokens_out=0,
                cost_usd=0.0
            )

        # 2. Проверка L2 кэша (semantic)
        cached_l2 = await self._check_l2_cache(query, tenant_id)
        if cached_l2:
            logger.info("rag.l2_cache_hit", query_preview=query[:50])
            return RAGResponse(
                answer=cached_l2,
                context=RAGContext(
                    chunks=[],
                    similarities=[],
                    total_tokens=0,
                    from_cache=True,
                    cache_level="l2"
                ),
                model="cache",
                tokens_in=len(query) // 4,  # Эмбеддинг стоит денег
                tokens_out=0,
                cost_usd=0.00002  # Примерная стоимость эмбеддинга
            )

        # 3. Semantic search
        search_results = await self._semantic_search(query, tenant_id, db)

        if not search_results:
            logger.warning("rag.no_results", tenant_id=tenant_id, query_preview=query[:50])
            # Возвращаем ответ о недостатке контекста
            return RAGResponse(
                answer="I don't have enough information to answer this question based on the provided documents.",
                context=RAGContext(chunks=[], similarities=[], total_tokens=0),
                model="none",
                tokens_in=0,
                tokens_out=0,
                cost_usd=0.0,
                confidence=0.0
            )

        # 4. Построение контекста
        context = await self._build_context(query, search_results, chat_history)

        # 5. Генерация ответа
        response = await self._generate_answer(query, context, chat_history)

        # 6. Кэширование результата (L2)
        embedding_hash = embedding_service.get_embedding_hash(query)
        await redis_service.set_semantic_cache(
            embedding_hash,
            tenant_id,
            response.answer,
            self.cache_ttl_hours
        )

        logger.info(
            "rag.query_complete",
            tenant_id=tenant_id,
            chunks_used=len(context.chunks),
            cost_usd=response.cost_usd
        )

        return response


# Глобальный экземпляр
rag_service = RAGService()
