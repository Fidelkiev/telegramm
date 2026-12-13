"""
Temporal activities - функции, выполняемые воркерами Temporal
"""

from temporalio import activity

import structlog

logger = structlog.get_logger()


@activity.defn
async def create_order_activity(order_data: dict) -> str:
    """Activity: создание заказа в БД"""
    logger.info("temporal.activity.create_order", order_data=order_data)
    # TODO: Реализация создания заказа
    return "order-123"


@activity.defn
async def process_payment_activity(payment_data: dict) -> str:
    """Activity: обработка платежа"""
    logger.info("temporal.activity.process_payment", payment_data=payment_data)
    # TODO: Реализация обработки платежа
    return "payment-456"


@activity.defn
async def send_notification_activity(notification_data: dict) -> bool:
    """Activity: отправка уведомления"""
    logger.info("temporal.activity.send_notification", notification_data=notification_data)
    # TODO: Реализация отправки уведомления (Telegram/email)
    return True


@activity.defn
async def cancel_order_activity(order_id: str) -> bool:
    """Compensating activity: отмена заказа"""
    logger.info("temporal.activity.cancel_order", order_id=order_id)
    # TODO: Реализация отмены заказа
    return True


@activity.defn
async def refund_payment_activity(payment_id: str) -> bool:
    """Compensating activity: возврат платежа"""
    logger.info("temporal.activity.refund_payment", payment_id=payment_id)
    # TODO: Реализация возврата
    return True
