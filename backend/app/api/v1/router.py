"""
Главный роутер API v1
"""

from fastapi import APIRouter

from app.api.v1.endpoints import bots, chats, documents, health, twa, webhooks

api_router = APIRouter()

# Основные эндпоинты
api_router.include_router(health.router, prefix="/health", tags=["health"])

# Telegram webhooks
api_router.include_router(webhooks.router, prefix="/webhooks", tags=["webhooks"])

# API endpoints
api_router.include_router(bots.router, prefix="/bots", tags=["bots"])
api_router.include_router(documents.router, prefix="/documents", tags=["documents"])
api_router.include_router(chats.router, prefix="/chats", tags=["chats"])
api_router.include_router(twa.router, prefix="/twa", tags=["twa"])

# TODO: добавить роутеры для:
# - tenants (управление клиентами)
# - analytics (метрики и статистика)
# - admin (административные операции)
