from typing import Optional, List
from datetime import datetime, timedelta
from sqlalchemy import select, and_
from loguru import logger

from database import AsyncSessionLocal
from models import PaymentTracker, PaymentStatus

class PaymentTrackerService:
    """Сервис отслеживания платежей"""
    
    async def create_tracker(
        self,
        payment_type: str,
        payment_id: str,
        invoice_id: str,
        user_id: int,
        amount: float,
        expires_in: int = 3600
    ) -> Optional[PaymentTracker]:
        """
        Создание трекера платежа
        """
        async with AsyncSessionLocal() as session:
            # Проверяем, нет ли уже такого трекера
            existing = await session.execute(
                select(PaymentTracker).where(
                    PaymentTracker.invoice_id == invoice_id
                )
            )
            if existing.scalar_one_or_none():
                logger.warning(f"Tracker for invoice {invoice_id} already exists")
                return None
            
            expires_at = datetime.utcnow() + timedelta(seconds=expires_in)
            
            tracker = PaymentTracker(
                payment_type=payment_type,
                payment_id=payment_id,
                invoice_id=invoice_id,
                user_id=user_id,
                amount=amount,
                expires_at=expires_at,
                status=PaymentStatus.PENDING
            )
            
            session.add(tracker)
            await session.commit()
            await session.refresh(tracker)
            
            logger.info(f"Payment tracker created: {tracker.id} for invoice {invoice_id}")
            return tracker
    
    async def get_tracker_by_invoice(self, invoice_id: str) -> Optional[PaymentTracker]:
        """
        Получение трекера по ID инвойса
        """
        async with AsyncSessionLocal() as session:
            result = await session.execute(
                select(PaymentTracker).where(
                    PaymentTracker.invoice_id == invoice_id
                )
            )
            return result.scalar_one_or_none()
    
    async def get_expired_trackers(self) -> List[PaymentTracker]:
        """
        Получение всех просроченных трекеров
        """
        async with AsyncSessionLocal() as session:
            result = await session.execute(
                select(PaymentTracker).where(
                    and_(
                        PaymentTracker.status == PaymentStatus.PENDING,
                        PaymentTracker.expires_at <= datetime.utcnow()
                    )
                )
            )
            return result.scalars().all()

# Глобальный экземпляр
payment_tracker = PaymentTrackerService()