"""
API endpoints для управления документами базы знаний
"""

from typing import List
from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.services.document_processing_service import document_processing_service
from app.services.document_service import document_processor

router = APIRouter()


class DocumentUploadResponse(BaseModel):
    id: UUID
    filename: str
    status: str
    chunk_count: int


class DocumentResponse(BaseModel):
    id: UUID
    filename: str
    status: str
    chunk_count: int
    file_size: int
    mime_type: str


class ChunkResponse(BaseModel):
    id: UUID
    chunk_index: int
    token_count: int
    content_preview: str


@router.post("/upload", response_model=DocumentUploadResponse, status_code=status.HTTP_201_CREATED)
async def upload_document(
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db)
):
    """
    Загрузка документа (PDF, TXT) для индексации в базу знаний
    """
    # TODO: Получить tenant_id из контекста аутентификации
    tenant_id = UUID("11111111-1111-1111-1111-111111111111")  # Заглушка

    # Читаем файл
    content = await file.read()

    # Проверка размера (max 50MB)
    max_size = 50 * 1024 * 1024
    if len(content) > max_size:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="File too large. Maximum size is 50MB."
        )

    try:
        # Полный pipeline обработки
        document = await document_processing_service.process_document(
            db=db,
            tenant_id=tenant_id,
            filename=file.filename,
            content=content,
            mime_type=file.content_type or "application/octet-stream"
        )

        return DocumentUploadResponse(
            id=document.id,
            filename=document.filename,
            status=document.status,
            chunk_count=document.chunk_count
        )

    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )


@router.get("/", response_model=List[DocumentResponse])
async def list_documents(
    db: AsyncSession = Depends(get_db)
):
    """Список документов текущего tenant"""
    # TODO: Получить tenant_id из контекста аутентификации
    tenant_id = UUID("11111111-1111-1111-1111-111111111111")  # Заглушка

    documents = await document_processing_service.list_documents(db, tenant_id)

    return [
        DocumentResponse(
            id=doc.id,
            filename=doc.filename,
            status=doc.status,
            chunk_count=doc.chunk_count,
            file_size=doc.file_size,
            mime_type=doc.mime_type
        )
        for doc in documents
    ]


@router.get("/{document_id}/chunks", response_model=List[ChunkResponse])
async def get_document_chunks(
    document_id: UUID,
    db: AsyncSession = Depends(get_db)
):
    """Получение чанков документа"""
    # TODO: Получить tenant_id из контекста аутентификации
    tenant_id = UUID("11111111-1111-1111-1111-111111111111")  # Заглушка

    chunks = await document_processing_service.get_document_chunks(
        db, document_id, tenant_id
    )

    return [
        ChunkResponse(
            id=chunk.id,
            chunk_index=chunk.chunk_index,
            token_count=chunk.token_count,
            content_preview=chunk.content[:200] + "..." if len(chunk.content) > 200 else chunk.content
        )
        for chunk in chunks
    ]


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_document(
    document_id: UUID,
    db: AsyncSession = Depends(get_db)
):
    """Удаление документа и всех его чанков"""
    # TODO: Получить tenant_id из контекста аутентификации
    tenant_id = UUID("11111111-1111-1111-1111-111111111111")  # Заглушка

    success = await document_processing_service.delete_document(
        db, document_id, tenant_id
    )

    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found"
        )
