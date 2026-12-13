"""
Сервис для работы с Telegram Web Apps (TWA)
Валидация initData по спецификации Telegram
"""

import hashlib
import hmac
import json
import urllib.parse
from datetime import datetime, timedelta
from typing import Dict, Optional, Tuple
from uuid import UUID, uuid4

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.db.models import Tenant, User

logger = structlog.get_logger()


class TWAInitData:
    """Модель распарсенных initData"""
    
    def __init__(self, raw_data: Dict):
        self.user = raw_data.get("user", {})
        self.query_id = raw_data.get("query_id")
        self.auth_date = raw_data.get("auth_date")
        self.hash = raw_data.get("hash")
        self.chat_type = raw_data.get("chat_type")
        self.chat_instance = raw_data.get("chat_instance")
        self.start_param = raw_data.get("start_param")
        
    @property
    def telegram_id(self) -> int:
        return self.user.get("id", 0)
    
    @property
    def username(self) -> str:
        return self.user.get("username", "")
    
    @property
    def first_name(self) -> str:
        return self.user.get("first_name", "")
    
    @property
    def last_name(self) -> str:
        return self.user.get("last_name", "")
    
    @property
    def is_premium(self) -> bool:
        return self.user.get("is_premium", False)
    
    @property
    def language_code(self) -> str:
        return self.user.get("language_code", "en")


class TWAService:
    """Сервис для работы с Telegram Web Apps"""
    
    def __init__(self):
        self.bot_token = settings.TELEGRAM_BOT_TOKEN
        
    def _get_secret_key(self) -> bytes:
        """Генерация секретного ключа из токена бота"""
        # HMAC-SHA256 с ключом "WebAppData" и данными = токен бота
        secret = hmac.new(
            b"WebAppData",
            self.bot_token.encode(),
            hashlib.sha256
        ).digest()
        return secret
    
    def _parse_init_data(self, init_data_str: str) -> Dict:
        """Парсинг строки initData в словарь"""
        params = urllib.parse.parse_qs(init_data_str)
        result = {}
        
        for key, values in params.items():
            value = values[0]
            
            # Пытаемся распарсить JSON для user и receiver
            if key in ["user", "receiver", "chat"]:
                try:
                    result[key] = json.loads(value)
                except json.JSONDecodeError:
                    result[key] = value
            else:
                result[key] = value
                
        return result
    
    def verify_init_data(self, init_data_str: str) -> Tuple[bool, Optional[TWAInitData]]:
        """
        Верификация initData по спецификации Telegram
        
        Алгоритм:
        1. Парсим initData
        2. Удаляем hash из данных
        3. Сортируем ключи алфавитно
        4. Формируем data_check_string: key=value\nkey=value...
        5. HMAC-SHA256 от data_check_string
        6. Сравниваем с полученным hash
        
        Returns: (is_valid, parsed_data)
        """
        try:
            # Парсим данные
            parsed = self._parse_init_data(init_data_str)
            
            if "hash" not in parsed:
                logger.warning("twa.missing_hash")
                return False, None
                
            received_hash = parsed.pop("hash")
            
            # Проверка auth_date (не старше 24 часов)
            auth_date = int(parsed.get("auth_date", 0))
            current_time = int(datetime.utcnow().timestamp())
            
            if current_time - auth_date > 86400:  # 24 часа
                logger.warning("twa.auth_date_expired", auth_date=auth_date)
                return False, None
            
            # Формируем data_check_string
            # Сортируем ключи алфавитно
            sorted_keys = sorted(parsed.keys())
            
            data_check_parts = []
            for key in sorted_keys:
                value = parsed[key]
                if isinstance(value, (dict, list)):
                    value = json.dumps(value, separators=(',', ':'))
                data_check_parts.append(f"{key}={value}")
            
            data_check_string = "\n".join(data_check_parts)
            
            # Вычисляем HMAC-SHA256
            secret_key = self._get_secret_key()
            calculated_hash = hmac.new(
                secret_key,
                data_check_string.encode(),
                hashlib.sha256
            ).hexdigest()
            
            # Сравниваем хеши
            is_valid = hmac.compare_digest(calculated_hash, received_hash)
            
            if not is_valid:
                logger.warning(
                    "twa.invalid_hash",
                    calculated=calculated_hash[:16],
                    received=received_hash[:16]
                )
                return False, None
            
            # Возвращаем распарсенные данные
            init_data = TWAInitData(parsed)
            
            logger.info(
                "twa.verified",
                telegram_id=init_data.telegram_id,
                username=init_data.username
            )
            
            return True, init_data
            
        except Exception as e:
            logger.error("twa.verification_error", error=str(e))
            return False, None
    
    async def get_or_create_user(
        self,
        db: AsyncSession,
        init_data: TWAInitData,
        tenant_id: Optional[UUID] = None
    ) -> Tuple[User, bool]:
        """
        Получение или создание пользователя из TWA данных
        Returns: (user, is_new)
        """
        # Ищем по telegram_id
        result = await db.execute(
            select(User).where(User.telegram_id == str(init_data.telegram_id))
        )
        user = result.scalar_one_or_none()
        
        if user:
            # Обновляем данные
            user.username = init_data.username
            user.first_name = init_data.first_name
            user.last_name = init_data.last_name
            user.language_code = init_data.language_code
            user.last_login_at = datetime.utcnow()
            await db.commit()
            
            logger.info("twa.user_updated", user_id=str(user.id))
            return user, False
        
        # Создаём нового пользователя
        user = User(
            id=uuid4(),
            tenant_id=tenant_id or settings.DEFAULT_TENANT_ID,
            telegram_id=str(init_data.telegram_id),
            username=init_data.username,
            first_name=init_data.first_name,
            last_name=init_data.last_name,
            language_code=init_data.language_code,
            role="user",
            settings={
                "is_premium": init_data.is_premium,
                "source": "telegram_web_app"
            }
        )
        db.add(user)
        await db.commit()
        await db.refresh(user)
        
        logger.info("twa.user_created", user_id=str(user.id), telegram_id=init_data.telegram_id)
        return user, True
    
    def create_auth_response(self, user: User, init_data: TWAInitData) -> Dict:
        """Создание ответа для авторизованного пользователя"""
        return {
            "user": {
                "id": str(user.id),
                "telegram_id": user.telegram_id,
                "username": user.username,
                "first_name": user.first_name,
                "last_name": user.last_name,
                "role": user.role,
                "language_code": user.language_code
            },
            "init_data": {
                "query_id": init_data.query_id,
                "chat_type": init_data.chat_type,
                "start_param": init_data.start_param
            }
        }


# Глобальный экземпляр
twa_service = TWAService()
