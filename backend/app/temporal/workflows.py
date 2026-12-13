"""
Temporal workflows для долгоживущих процессов
Saga паттерн для мультишаговых сценариев с компенсациями
"""

from datetime import timedelta
from typing import List

from temporalio import workflow
from temporalio.common import RetryPolicy

# Импортируем activities
with workflow.unsafe.imports_passed_through():
    from app.temporal.activities import (
        create_order_activity,
        process_payment_activity,
        send_notification_activity,
        cancel_order_activity,
        refund_payment_activity,
    )


@workflow.defn
class OrderProcessingWorkflow:
    """
    Workflow обработки заказа с Saga компенсациями
    Шаги: создание заказа → оплата → уведомление
    """

    def __init__(self):
        self._order_id: str = ""
        self._payment_id: str = ""
        self._compensations: List[callable] = []

    @workflow.run
    async def run(self, order_data: dict) -> dict:
        """Основной метод workflow"""
        
        try:
            # Шаг 1: Создание заказа
            self._order_id = await workflow.execute_activity(
                create_order_activity,
                order_data,
                start_to_close_timeout=timedelta(seconds=30),
                retry_policy=RetryPolicy(
                    initial_interval=timedelta(seconds=1),
                    maximum_interval=timedelta(seconds=10),
                    maximum_attempts=3,
                ),
            )
            
            # Регистрация компенсации
            self._compensations.append(lambda: cancel_order_activity(self._order_id))
            
            # Шаг 2: Обработка оплаты
            self._payment_id = await workflow.execute_activity(
                process_payment_activity,
                {"order_id": self._order_id, "amount": order_data["amount"]},
                start_to_close_timeout=timedelta(seconds=60),
                retry_policy=RetryPolicy(
                    initial_interval=timedelta(seconds=1),
                    maximum_interval=timedelta(seconds=10),
                    maximum_attempts=3,
                ),
            )
            
            # Регистрация компенсации
            self._compensations.append(lambda: refund_payment_activity(self._payment_id))
            
            # Шаг 3: Отправка уведомления
            await workflow.execute_activity(
                send_notification_activity,
                {
                    "order_id": self._order_id,
                    "user_id": order_data["user_id"],
                    "status": "confirmed"
                },
                start_to_close_timeout=timedelta(seconds=30),
                retry_policy=RetryPolicy(
                    initial_interval=timedelta(seconds=1),
                    maximum_attempts=3,
                ),
            )
            
            return {
                "success": True,
                "order_id": self._order_id,
                "payment_id": self._payment_id,
                "status": "completed"
            }
            
        except Exception as e:
            # Saga: выполняем компенсации в обратном порядке
            await self._execute_compensations()
            raise
    
    async def _execute_compensations(self):
        """Выполнение компенсирующих транзакций"""
        for compensation in reversed(self._compensations):
            try:
                await compensation()
            except Exception as e:
                # Логируем ошибку компенсации, но продолжаем
                workflow.logger.error(f"Compensation failed: {e}")


@workflow.defn
class HumanInTheLoopWorkflow:
    """
    Workflow с ожиданием действия оператора (human-in-the-loop)
    """

    def __init__(self):
        self._approved = False
        self._operator_response: dict = {}

    @workflow.run
    async def run(self, request_data: dict) -> dict:
        """Ожидание подтверждения оператора"""
        
        # Отправляем запрос оператору
        await workflow.execute_activity(
            send_notification_activity,
            {
                "type": "operator_request",
                "request_id": request_data["id"],
                "priority": request_data.get("priority", "normal"),
                "context": request_data
            },
            start_to_close_timeout=timedelta(seconds=30),
        )
        
        # Ждём подтверждения (максимум 24 часа)
        await workflow.wait_condition(
            lambda: self._approved,
            timeout=timedelta(hours=24)
        )
        
        if not self._approved:
            return {
                "success": False,
                "reason": "timeout",
                "message": "Operator did not respond within 24 hours"
            }
        
        return {
            "success": True,
            "operator_id": self._operator_response.get("operator_id"),
            "resolved_at": workflow.now().isoformat()
        }

    @workflow.signal
    async def approve(self, response: dict):
        """Сигнал подтверждения от оператора"""
        self._approved = True
        self._operator_response = response

    @workflow.signal
    async def reject(self, reason: str):
        """Сигнал отклонения от оператора"""
        self._approved = False
        self._operator_response = {"reason": reason}
