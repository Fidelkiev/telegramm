"""
API endpoints для управления чатами и сообщениями
"""

from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import get_current_tenant_id, get_tenant_db
from app.services.rag_service import rag_service
from app.services.redis_service import redis_service

router = APIRouter()


class SendMessageRequest(BaseModel):
    message: str
    chat_id: Optional[UUID] = None


class MessageResponse(BaseModel):
    id: UUID
    role: str
    content: str
    created_at: str


class ChatResponse(BaseModel):
    id: UUID
    bot_id: UUID
    status: str
    messages: List[MessageResponse]


class ChatListItem(BaseModel):
    id: UUID
    bot_name: str
    last_message: Optional[str]
    updated_at: str


@router.post("/send", response_model=MessageResponse)
async def send_message(
    request: SendMessageRequest,
    db: AsyncSession = Depends(get_tenant_db),
    tenant_id: UUID = Depends(get_current_tenant_id),
):
    """
    Отправка сообщения в чат и получение ответа от ИИ
    """
    response = await rag_service.query(
        query=request.message,
        tenant_id=str(tenant_id),
        db=db
    )

    return MessageResponse(
        id=UUID("00000000-0000-0000-0000-000000000001"),
        role="assistant",
        content=response.answer,
        created_at="2024-01-01T00:00:00Z"
    )


@router.get("/", response_model=List[ChatListItem])
async def list_chats(
    bot_id: Optional[UUID] = None,
    db: AsyncSession = Depends(get_tenant_db)
):
    """Список чатов с пагинацией и фильтрацией"""
    # TODO: Реализация с RLS
    return []


@router.get("/{chat_id}", response_model=ChatResponse)
async def get_chat(
    chat_id: UUID,
    db: AsyncSession = Depends(get_tenant_db)
):
    """Получение полной истории чата"""
    # TODO: Реализация с RLS
    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail="Chat not found"
    )
