"""
Telegram Web Apps (TWA) endpoints
Авторизация через initData, история диалогов, форма обратной связи
"""

from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.db.session import get_db
from app.services.twa_service import twa_service, TWAInitData

router = APIRouter()


class TWAAuthRequest(BaseModel):
    init_data: str
    bot_id: str


class TWAAuthResponse(BaseModel):
    success: bool
    user_id: Optional[int] = None
    first_name: Optional[str] = None
    username: Optional[str] = None


@router.post("/auth", response_model=TWAAuthResponse)
async def twa_auth(
    request: TWAAuthRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    Авторизация через Telegram WebApp initData
    
    1. Валидация initData подписи
    2. Получение или создание пользователя
    3. Возврат данных сессии
    """
    # Валидация initData
    is_valid, init_data = twa_service.verify_init_data(request.init_data)
    
    if not is_valid:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid initData signature"
        )
    
    # Получаем или создаём пользователя
    user, is_new = await twa_service.get_or_create_user(db, init_data)
    
    return TWAAuthResponse(
        success=True,
        user_id=user.telegram_id,
        first_name=user.first_name,
        username=user.username,
        is_new=is_new
    )


@router.get("/chats")
async def twa_chat_history(
    init_data: str = Header(..., alias="X-Telegram-Init-Data"),
    db: AsyncSession = Depends(get_db)
):
    """
    Получение истории диалогов для TWA пользователя
    """
    # Валидация initData
    is_valid, parsed_data = twa_service.verify_init_data(init_data)
    if not is_valid:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid initData"
        )
    
    # Находим пользователя
    from app.db.models import Chat, Message
    from sqlalchemy import select
    
    result = await db.execute(
        select(User).where(User.telegram_id == str(parsed_data.telegram_id))
    )
    user = result.scalar_one_or_none()
    
    if not user:
        return {"chats": []}
    
    # Получаем чаты пользователя
    result = await db.execute(
        select(Chat)
        .where(Chat.user_id == user.id)
        .order_by(Chat.updated_at.desc())
    )
    chats = result.scalars().all()
    
    return {
        "chats": [
            {
                "id": str(chat.id),
                "status": chat.status,
                "last_message": chat.last_message,
                "updated_at": chat.updated_at.isoformat() if chat.updated_at else None
            }
            for chat in chats
        ]
    }


@router.post("/feedback")
async def twa_feedback(
    message: str,
    chat_id: Optional[str] = None,
    rating: Optional[int] = None,
    init_data: str = Header(..., alias="X-Telegram-Init-Data"),
    db: AsyncSession = Depends(get_db)
):
    """
    Форма обратной связи из TWA
    """
    # Валидация initData
    is_valid, parsed_data = twa_service.verify_init_data(init_data)
    if not is_valid:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid initData"
        )
    
    # Сохраняем фидбэк
    from app.db.models import Feedback
    from uuid import uuid4
    
    feedback = Feedback(
        id=uuid4(),
        user_telegram_id=str(parsed_data.telegram_id),
        chat_id=UUID(chat_id) if chat_id else None,
        score=rating or 0,
        comment=message
    )
    db.add(feedback)
    await db.commit()
    
    return {"success": True, "feedback_id": str(feedback.id)}


@router.post("/operator-request")
async def twa_operator_request(
    chat_id: str,
    init_data: str = Header(..., alias="X-Telegram-Init-Data")
):
    """
    Запрос оператора из TWA
    """
    # TODO: Создание сессии handoff
    return {"success": True, "message": "Operator will join shortly"}
