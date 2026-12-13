"""
Temporal Worker - запуск и управление воркерами обработки workflow
"""

import asyncio

from temporalio.client import Client
from temporalio.worker import Worker

from app.core.config import settings
from app.temporal.activities import (
    cancel_order_activity,
    create_order_activity,
    process_payment_activity,
    refund_payment_activity,
    send_notification_activity,
)
from app.temporal.workflows import HumanInTheLoopWorkflow, OrderProcessingWorkflow


async def run_worker():
    """Запуск Temporal Worker"""
    
    # Подключение к Temporal Server
    client = await Client.connect(settings.TEMPORAL_HOST)
    
    # Создание воркера
    worker = Worker(
        client,
        task_queue="tnc-task-queue",
        workflows=[OrderProcessingWorkflow, HumanInTheLoopWorkflow],
        activities=[
            create_order_activity,
            process_payment_activity,
            send_notification_activity,
            cancel_order_activity,
            refund_payment_activity,
        ],
    )
    
    print(f"Starting Temporal Worker on {settings.TEMPORAL_HOST}")
    await worker.run()


if __name__ == "__main__":
    asyncio.run(run_worker())
