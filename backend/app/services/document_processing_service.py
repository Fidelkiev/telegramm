"""
Сервис для обработки документов с сохранением в БД и генерацией эмбеддингов
"""

from typing import List
from uuid import UUID

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.db.models import Chunk, Document
from app.services.document_service import document_processor, DocumentChunk
from app.services.embedding_service import embedding_service

logger = structlog.get_logger()


class DocumentProcessingService:
    """Полный pipeline обработки документов"""

    async def process_document(
        self,
        db: AsyncSession,
        tenant_id: UUID,
        filename: str,
        content: bytes,
        mime_type: str
    ) -> Document:
        """
        Полный pipeline обработки документа:
        1. Извлечение текста
        2. Chunking
        3. Генерация эмбеддингов
        4. Сохранение в БД
        """
        # Создаём запись документа
        document = Document(
            tenant_id=tenant_id,
            filename=filename,
            file_size=len(content),
            mime_type=mime_type,
            status="processing",
            chunk_count=0
        )
        db.add(document)
        await db.commit()
        await db.refresh(document)

        try:
            # Шаг 1: Извлечение текста
            logger.info(
                "document.extracting",
                document_id=str(document.id),
                filename=filename
            )

            extracted_doc = document_processor.extract(content, filename, mime_type)

            # Шаг 2: Chunking
            chunks: List[DocumentChunk] = document_processor.create_chunks(extracted_doc)

            logger.info(
                "document.chunked",
                document_id=str(document.id),
                chunk_count=len(chunks)
            )

            # Шаг 3: Генерация эмбеддингов
            chunk_texts = [chunk.content for chunk in chunks]
            embeddings = await embedding_service.embed(chunk_texts)

            logger.info(
                "document.embeddings_generated",
                document_id=str(document.id),
                embedding_count=len(embeddings)
            )

            # Шаг 4: Сохранение чанков
            for i, (chunk, embedding) in enumerate(zip(chunks, embeddings)):
                db_chunk = Chunk(
                    document_id=document.id,
                    tenant_id=tenant_id,
                    content=chunk.content,
                    embedding=embedding,
                    chunk_index=chunk.chunk_index,
                    token_count=chunk.token_count,
                    metadata={
                        "page_number": chunk.page_number,
                        "source_chunk": chunk.metadata
                    }
                )
                db.add(db_chunk)

            # Обновляем статус документа
            document.status = "indexed"
            document.chunk_count = len(chunks)

            await db.commit()

            logger.info(
                "document.indexed",
                document_id=str(document.id),
                chunk_count=len(chunks)
            )

            return document

        except Exception as e:
            # Отмечаем ошибку
            document.status = "failed"
            document.metadata = {"error": str(e)}
            await db.commit()

            logger.error(
                "document.processing_failed",
                document_id=str(document.id),
                error=str(e)
            )
            raise

    async def list_documents(
        self,
        db: AsyncSession,
        tenant_id: UUID
    ) -> List[Document]:
        """Список документов tenant"""
        result = await db.execute(
            select(Document)
            .where(Document.tenant_id == tenant_id)
            .order_by(Document.created_at.desc())
        )
        return result.scalars().all()

    async def get_document(
        self,
        db: AsyncSession,
        document_id: UUID,
        tenant_id: UUID
    ) -> Document:
        """Получение документа"""
        result = await db.execute(
            select(Document)
            .where(Document.id == document_id)
            .where(Document.tenant_id == tenant_id)
        )
        return result.scalar_one_or_none()

    async def get_document_chunks(
        self,
        db: AsyncSession,
        document_id: UUID,
        tenant_id: UUID
    ) -> List[Chunk]:
        """Получение чанков документа"""
        result = await db.execute(
            select(Chunk)
            .where(Chunk.document_id == document_id)
            .where(Chunk.tenant_id == tenant_id)
            .order_by(Chunk.chunk_index)
        )
        return result.scalars().all()

    async def delete_document(
        self,
        db: AsyncSession,
        document_id: UUID,
        tenant_id: UUID
    ) -> bool:
        """Удаление документа и всех его чанков (CASCADE)"""
        document = await self.get_document(db, document_id, tenant_id)
        if not document:
            return False

        await db.delete(document)
        await db.commit()

        logger.info(
            "document.deleted",
            document_id=str(document_id),
            tenant_id=str(tenant_id)
        )
        return True


# Глобальный экземпляр
document_processing_service = DocumentProcessingService()
