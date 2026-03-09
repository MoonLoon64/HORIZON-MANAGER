import asyncio
from datetime import datetime
from loguru import logger
from sqlalchemy import select

from database import AsyncSessionLocal
from models import PaymentTracker, PaymentStatus, Deal, DealStatus, Deposit, DepositStatus

class PaymentChecker:
    """
    Фоновый планировщик для проверки зависших платежей
    """
    
    def __init__(self, check_interval: int = 60):
        self.check_interval = check_interval
        self.is_running = False
        self.task = None
    
    async def start(self):
        """Запуск планировщика"""
        self.is_running = True
        self.task = asyncio.create_task(self._run())
        logger.info("✅ Payment checker started")
    
    async def stop(self):
        """Остановка планировщика"""
        self.is_running = False
        if self.task:
            self.task.cancel()
            try:
                await self.task
            except asyncio.CancelledError:
                pass
        logger.info("Payment checker stopped")
    
    async def _run(self):
        """Основной цикл"""
        while self.is_running:
            try:
                await self._check_expired()
            except Exception as e:
                logger.error(f"Error in payment checker: {e}")
            
            await asyncio.sleep(self.check_interval)
    
    async def _check_expired(self):
        """Проверка просроченных трекеров"""
        try:
            async with AsyncSessionLocal() as session:
                # Ищем просроченные трекеры
                result = await session.execute(
                    select(PaymentTracker).where(
                        PaymentTracker.status == PaymentStatus.PENDING,
                        PaymentTracker.expires_at < datetime.utcnow()
                    )
                )
                expired = result.scalars().all()
                
                for tracker in expired:
                    logger.info(f"Processing expired tracker: {tracker.id}")
                    
                    # Обновляем статус трекера
                    tracker.status = PaymentStatus.FAILED
                    tracker.updated_at = datetime.utcnow()
                    
                    # Обновляем связанные сущности отдельными запросами
                    if tracker.payment_type == "deal":
                        # Отменяем сделку
                        deal_result = await session.execute(
                            select(Deal).where(Deal.deal_id == tracker.payment_id)
                        )
                        deal = deal_result.scalar_one_or_none()
                        
                        if deal and deal.status == DealStatus.PENDING:
                            deal.status = DealStatus.EXPIRED
                            logger.info(f"Deal {deal.deal_id} expired")
                    
                    elif tracker.payment_type == "deposit":
                        # Удаляем депозит
                        try:
                            deposit_id = int(tracker.payment_id)
                            deposit_result = await session.execute(
                                select(Deposit).where(Deposit.id == deposit_id)
                            )
                            deposit = deposit_result.scalar_one_or_none()
                            
                            if deposit and deposit.status == DepositStatus.PENDING_PAYMENT:
                                await session.delete(deposit)
                                logger.info(f"Deposit {deposit_id} expired and deleted")
                        except:
                            pass
                    
                    await session.commit()
        except Exception as e:
            logger.error(f"Error in _check_expired: {e}")

# Глобальный экземпляр
payment_checker = PaymentChecker()