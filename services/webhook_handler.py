from typing import Dict, Any, Optional
from loguru import logger
from datetime import datetime
from sqlalchemy import select, update
import asyncio

from database import AsyncSessionLocal
from models import Deal, Deposit, PaymentTracker, PaymentStatus, DealStatus, DepositStatus
from services.payment_tracker import payment_tracker
from validators.payment_validator import payment_validator
from utils.emoji import emoji_text
from config import config

class WebhookHandler:
    """Обработчик вебхуков от CryptoPay"""
    
    async def process_webhook(self, data: Dict[str, Any]) -> bool:
        """
        Обработка входящего вебхука
        
        Формат данных:
        {
            "update_id": 123456,
            "update_type": "invoice_paid",
            "payload": {
                "invoice_id": 123456789,
                "status": "paid",
                "amount": "100.00",
                "currency": "USD",
                ...
            }
        }
        """
        try:
            # Получаем тип обновления
            update_type = data.get("update_type")
            payload = data.get("payload", {})
            
            if update_type == "invoice_paid":
                return await self._handle_invoice_paid(payload)
            elif update_type == "invoice_expired":
                return await self._handle_invoice_expired(payload)
            else:
                logger.info(f"Unhandled webhook type: {update_type}")
                return True
                
        except Exception as e:
            logger.error(f"Webhook processing error: {e}")
            return False
    
    async def _handle_invoice_paid(self, payload: Dict[str, Any]) -> bool:
        """Обработка оплаченного инвойса"""
        invoice_id = str(payload.get("invoice_id"))
        amount = float(payload.get("amount", 0))
        currency = payload.get("currency", "USD")
        paid_at = payload.get("paid_at")
        
        logger.info(f"Invoice paid: {invoice_id}, amount: {amount} {currency}")
        
        # Ищем трекер платежа
        async with AsyncSessionLocal() as session:
            tracker = await payment_tracker.get_tracker_by_invoice(invoice_id)
            
            if not tracker:
                logger.warning(f"Tracker not found for invoice {invoice_id}")
                return False
            
            # Проверяем, не обработан ли уже платеж
            if tracker.status == PaymentStatus.COMPLETED:
                logger.info(f"Payment {invoice_id} already processed")
                return True
            
            # Проверяем сумму и валюту
            is_valid_amount, amount_error = payment_validator.validate_payment_amount(
                tracker.amount, amount, currency
            )
            
            is_valid_currency, currency_error = payment_validator.validate_currency(
                "USD", currency
            )
            
            if not is_valid_amount or not is_valid_currency:
                error_msg = amount_error or currency_error
                logger.error(f"Payment validation failed: {error_msg}")
                
                # Отмечаем ошибку
                tracker.status = PaymentStatus.FAILED
                tracker.updated_at = datetime.utcnow()
                await session.commit()
                
                # Уведомляем пользователя об ошибке
                await self._notify_payment_error(tracker, error_msg)
                return False
            
            # Отмечаем, что вебхук получен
            tracker.webhook_received = True
            tracker.status = PaymentStatus.PROCESSING
            tracker.updated_at = datetime.utcnow()
            await session.commit()
            
            # Обрабатываем в зависимости от типа
            if tracker.payment_type == "deal":
                success = await self._process_deal_payment(tracker, amount, currency)
            else:  # deposit
                success = await self._process_deposit_payment(tracker, amount, currency)
            
            if success:
                tracker.status = PaymentStatus.COMPLETED
                tracker.updated_at = datetime.utcnow()
                await session.commit()
                logger.info(f"Payment {invoice_id} processed successfully")
            
            return success
    
    async def _handle_invoice_expired(self, payload: Dict[str, Any]) -> bool:
        """Обработка просроченного инвойса"""
        invoice_id = str(payload.get("invoice_id"))
        
        logger.info(f"Invoice expired: {invoice_id}")
        
        async with AsyncSessionLocal() as session:
            tracker = await payment_tracker.get_tracker_by_invoice(invoice_id)
            
            if not tracker:
                logger.warning(f"Tracker not found for invoice {invoice_id}")
                return False
            
            if tracker.status == PaymentStatus.PENDING:
                tracker.status = PaymentStatus.FAILED
                tracker.updated_at = datetime.utcnow()
                await session.commit()
                
                # Отменяем сделку или депозит
                if tracker.payment_type == "deal":
                    await self._cancel_expired_deal(tracker)
                else:
                    await self._cancel_expired_deposit(tracker)
            
            return True
    
    async def _process_deal_payment(
        self, 
        tracker: PaymentTracker, 
        amount: float, 
        currency: str
    ) -> bool:
        """Обработка оплаты сделки"""
        async with AsyncSessionLocal() as session:
            # Получаем сделку
            result = await session.execute(
                select(Deal).where(Deal.deal_id == tracker.payment_id)
            )
            deal = result.scalar_one_or_none()
            
            if not deal:
                logger.error(f"Deal {tracker.payment_id} not found")
                return False
            
            if deal.status != DealStatus.PENDING:
                logger.info(f"Deal {deal.deal_id} already processed")
                return True
            
            # Обновляем статус
            deal.status = DealStatus.PAID
            deal.updated_at = datetime.utcnow()
            
            await session.commit()
            
            # Уведомляем участников
            await self._notify_deal_paid(deal)
            
            return True
    
    async def _process_deposit_payment(
        self,
        tracker: PaymentTracker,
        amount: float,
        currency: str
    ) -> bool:
        """Обработка оплаты депозита"""
        async with AsyncSessionLocal() as session:
            # Получаем депозит
            deposit_id = int(tracker.payment_id)
            result = await session.execute(
                select(Deposit).where(Deposit.id == deposit_id)
            )
            deposit = result.scalar_one_or_none()
            
            if not deposit:
                logger.error(f"Deposit {deposit_id} not found")
                return False
            
            if deposit.status != DepositStatus.PENDING_PAYMENT:
                logger.info(f"Deposit {deposit_id} already processed")
                return True
            
            # Обновляем статус
            deposit.status = DepositStatus.ACTIVE
            
            await session.commit()
            
            # Публикуем в канал
            await self._publish_deposit_to_channel(deposit)
            
            # Уведомляем пользователя
            await self._notify_deposit_paid(deposit)
            
            return True
    
    async def _cancel_expired_deal(self, tracker: PaymentTracker):
        """Отмена просроченной сделки"""
        async with AsyncSessionLocal() as session:
            result = await session.execute(
                select(Deal).where(Deal.deal_id == tracker.payment_id)
            )
            deal = result.scalar_one_or_none()
            
            if deal and deal.status == DealStatus.PENDING:
                deal.status = DealStatus.EXPIRED
                await session.commit()
                
                # Уведомляем участников
                await self._notify_deal_expired(deal)
    
    async def _cancel_expired_deposit(self, tracker: PaymentTracker):
        """Удаление просроченного депозита"""
        async with AsyncSessionLocal() as session:
            deposit_id = int(tracker.payment_id)
            result = await session.execute(
                select(Deposit).where(Deposit.id == deposit_id)
            )
            deposit = result.scalar_one_or_none()
            
            if deposit and deposit.status == DepositStatus.PENDING_PAYMENT:
                await session.delete(deposit)
                await session.commit()
                
                # Уведомляем пользователя
                await self._notify_deposit_expired(deposit, tracker.user_id)
    
    async def _notify_deal_paid(self, deal: Deal):
        """Уведомление об оплате сделки"""
        from aiogram import Bot
        bot = Bot(token=config.BOT_TOKEN)
        
        try:
            # Уведомление продавцу
            await bot.send_message(
                deal.seller_id,
                f"<b># {config.BOT_NAME} | Оплата получена</b>\n\n"
                f"{emoji_text('✅')} <b>Покупатель оплатил сделку #{deal.deal_id}</b>\n\n"
                f"<b>Сумма:</b> {deal.amount:.2f}$\n"
                f"<b>Описание:</b> {deal.description}\n\n"
                f"<b>━━━━━━━━━━━━━━━━</b>\n\n"
                f"{emoji_text('💎')} <i>Отправьте товар и нажмите кнопку ниже:</i>",
                reply_markup=self._get_goods_sent_keyboard(deal.deal_id),
                parse_mode="HTML"
            )
            
            # Уведомление покупателю
            await bot.send_message(
                deal.buyer_id,
                f"<b># {config.BOT_NAME}</b>\n\n"
                f"{emoji_text('✅')} <b>Оплата по сделке #{deal.deal_id} подтверждена!</b>\n\n"
                f"{emoji_text('💎')} <i>Ожидайте отправки товара от продавца</i>",
                parse_mode="HTML"
            )
        except Exception as e:
            logger.error(f"Failed to notify deal paid: {e}")
        finally:
            await bot.session.close()
    
    async def _notify_payment_error(self, tracker: PaymentTracker, error: str):
        """Уведомление об ошибке платежа"""
        from aiogram import Bot
        bot = Bot(token=config.BOT_TOKEN)
        
        try:
            await bot.send_message(
                tracker.user_id,
                f"<b># {config.BOT_NAME} | Ошибка платежа</b>\n\n"
                f"{emoji_text('⛔')} <b>Обнаружена проблема с платежом:</b>\n"
                f"{error}\n\n"
                f"{emoji_text('💎')} <i>Обратитесь в поддержку: @{config.SUPPORT_USERNAME}</i>",
                parse_mode="HTML"
            )
        except Exception as e:
            logger.error(f"Failed to notify payment error: {e}")
        finally:
            await bot.session.close()
    
    async def _publish_deposit_to_channel(self, deposit: Deposit):
        """Публикация депозита в канал"""
        if not config.DEPOSIT_CHANNEL_ID or config.DEPOSIT_CHANNEL_ID == 0:
            return
        
        from aiogram import Bot
        bot = Bot(token=config.BOT_TOKEN)
        
        try:
            # Получаем username пользователя
            async with AsyncSessionLocal() as session:
                result = await session.execute(
                    select(User).where(User.tg_id == deposit.user_id)
                )
                user = result.scalar_one()
                username = user.username or f"user_{deposit.user_id}"
            
            post_text = (
                f"🔒 <b>СТРАХОВОЙ ДЕПОЗИТ</b>\n\n"
                f"Пользователь @{username} внёс страховой депозит "
                f"в размере <b>{deposit.amount}$</b>\n\n"
                f"#{username} #депозит"
            )
            
            await bot.send_message(
                config.DEPOSIT_CHANNEL_ID,
                post_text,
                parse_mode="HTML"
            )
            logger.info(f"Deposit post published for user {deposit.user_id}")
        except Exception as e:
            logger.error(f"Failed to publish deposit post: {e}")
        finally:
            await bot.session.close()
    
    def _get_goods_sent_keyboard(self, deal_id: str):
        """Клавиатура для отправки товара"""
        from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
        
        return InlineKeyboardMarkup(inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=f"{emoji_text('📦')} Товар передан",
                    callback_data=f"deal_goods_sent_{deal_id}"
                )
            ],
            [
                InlineKeyboardButton(
                    text=f"{emoji_text('💔')} Открыть спор",
                    callback_data=f"deal_dispute_{deal_id}"
                )
            ]
        ])

# Глобальный экземпляр
webhook_handler = WebhookHandler()