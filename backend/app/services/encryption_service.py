"""
Сервис шифрования для хранения секретов (bot tokens, API keys)
Поддерживает: AWS KMS, GCP KMS, локальное шифрование (dev only)
"""

import base64
import os
from abc import ABC, abstractmethod
from typing import Optional

from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

from app.core.config import settings


class KeyProvider(ABC):
    """Абстрактный интерфейс для провайдеров ключей"""

    @abstractmethod
    async def encrypt(self, plaintext: str) -> str:
        """Шифрование текста, возвращает base64-encoded ciphertext"""
        pass

    @abstractmethod
    async def decrypt(self, ciphertext: str) -> str:
        """Дешифрование base64-encoded ciphertext"""
        pass


class LocalKeyProvider(KeyProvider):
    """
    Локальное шифрование через Fernet.
    Только для development! В production использовать KMS.
    """

    def __init__(self, key: Optional[str] = None):
        if key:
            # Используем предоставленный ключ
            key_bytes = key.encode()
        else:
            # Генерируем ключ из SECRET_KEY
            kdf = PBKDF2HMAC(
                algorithm=hashes.SHA256(),
                length=32,
                salt=b"tnc_salt_v1",
                iterations=480000,
            )
            key_bytes = base64.urlsafe_b64encode(
                kdf.derive(settings.SECRET_KEY.encode())
            )

        self._fernet = Fernet(key_bytes)

    async def encrypt(self, plaintext: str) -> str:
        encrypted = self._fernet.encrypt(plaintext.encode())
        return base64.urlsafe_b64encode(encrypted).decode()

    async def decrypt(self, ciphertext: str) -> str:
        encrypted = base64.urlsafe_b64decode(ciphertext.encode())
        decrypted = self._fernet.decrypt(encrypted)
        return decrypted.decode()


class AWSKMSProvider(KeyProvider):
    """AWS KMS провайдер (заглушка для MVP)"""

    def __init__(self, key_id: str):
        self._key_id = key_id
        # TODO: инициализация boto3 клиента

    async def encrypt(self, plaintext: str) -> str:
        # TODO: реализация через AWS KMS
        raise NotImplementedError("AWS KMS not implemented in MVP")

    async def decrypt(self, ciphertext: str) -> str:
        # TODO: реализация через AWS KMS
        raise NotImplementedError("AWS KMS not implemented in MVP")


class GCPKMSProvider(KeyProvider):
    """GCP KMS провайдер (заглушка для MVP)"""

    def __init__(self, key_id: str):
        self._key_id = key_id
        # TODO: инициализация google-cloud-kms клиента

    async def encrypt(self, plaintext: str) -> str:
        raise NotImplementedError("GCP KMS not implemented in MVP")

    async def decrypt(self, ciphertext: str) -> str:
        raise NotImplementedError("GCP KMS not implemented in MVP")


class EncryptionService:
    """
    Сервис шифрования с поддержкой разных провайдеров.
    В MVP используется LocalKeyProvider, в production - AWS/GCP KMS.
    """

    def __init__(self):
        self._provider: Optional[KeyProvider] = None

    def _get_provider(self) -> KeyProvider:
        if self._provider is None:
            if settings.KMS_PROVIDER == "aws":
                if not settings.ENCRYPTION_KEY_ID:
                    raise ValueError("ENCRYPTION_KEY_ID required for AWS KMS")
                self._provider = AWSKMSProvider(settings.ENCRYPTION_KEY_ID)
            elif settings.KMS_PROVIDER == "gcp":
                if not settings.ENCRYPTION_KEY_ID:
                    raise ValueError("ENCRYPTION_KEY_ID required for GCP KMS")
                self._provider = GCPKMSProvider(settings.ENCRYPTION_KEY_ID)
            else:
                # Local provider для development
                self._provider = LocalKeyProvider()
        return self._provider

    async def encrypt(self, plaintext: str) -> str:
        """Шифрование строки"""
        return await self._get_provider().encrypt(plaintext)

    async def decrypt(self, ciphertext: str) -> str:
        """Дешифрование строки"""
        return await self._get_provider().decrypt(ciphertext)

    def rotate_key_indicator(self) -> str:
        """
        Возвращает индикатор версии ключа для key rotation.
        Формат: "v1:base64_ciphertext"
        """
        return "v1"


# Глобальный экземпляр
encryption_service = EncryptionService()
