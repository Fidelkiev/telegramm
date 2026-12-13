"""
Standalone worker для обработки сообщений из Redis Streams
Запуск: python worker.py
"""

import asyncio
import signal
import sys

import structlog

from app.core.config import settings
from app.core.logging import configure_logging
from app.services.message_processor import message_processor

logger = structlog.get_logger()


async def main():
    """Главная функция worker"""
    configure_logging()
    logger.info("worker.starting", version="2.0.0")

    # Обработка сигналов
    def signal_handler(sig, frame):
        logger.info("worker.shutdown_signal", signal=sig)
        asyncio.create_task(message_processor.stop())

    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)

    try:
        await message_processor.start()
    except Exception as e:
        logger.error("worker.fatal_error", error=str(e))
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
