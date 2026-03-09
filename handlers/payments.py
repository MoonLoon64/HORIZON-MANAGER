from aiogram import Router, F
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from sqlalchemy import select
from sqlalchemy.orm import joinedload
from loguru import logger
from datetime import datetime

from database import AsyncSessionLocal
from models import Deal, DealStatus, User, PaymentTracker
from keyboards import get_back_to_main_keyboard
from config import config
from services.crypto_pay import crypto_pay
from services.payment_tracker import payment_tracker
from utils.emoji import emoji_text

router = Router()

@router.callback_query(F.data.startswith("check_payment_"))
async def check_payment(callback: CallbackQuery):
    """
    Ручная проверка оплаты (как запасной вариант)
    """
    await callback.answer(f"{emoji_text('⏳')} Проверяю оплату...")
    
    parts = callback.data.replace("check_payment_", "").split("_")
    if len(parts) == 2:
        deal_id = parts[0]
        invoice_id = int(parts[1])
    else:
        deal_id = callback.data.replace("check_payment_", "")
        invoice_id = None
    
    async with AsyncSessionLocal() as session:
        # Получаем сделку
        result = await session.execute(
            select(Deal)
            .options(joinedload(Deal.seller))
            .where(Deal.deal_id == deal_id)
        )
        deal = result.scalar_one_or_none()
        
        if not deal:
            await callback.message.edit_text(
                f"{emoji_text('⛔')} <b>Сделка не найдена</b>",
                reply_markup=get_back_to_main_keyboard(),
                parse_mode="HTML"
            )
            return
        
        # Если нет invoice_id, берём из сделки
        if not invoice_id and deal.crypto_invoice_id:
            invoice_id = int(deal.crypto_invoice_id)
        
        if not invoice_id:
            await callback.message.edit_text(
                f"{emoji_text('⛔')} <b>Нет информации о платеже</b>",
                reply_markup=get_back_to_main_keyboard(),
                parse_mode="HTML"
            )
            return
        
        # Проверяем статус через API
        try:
            invoice = await crypto_pay.get_invoice(invoice_id)
            
            if not invoice:
                await callback.message.edit_text(
                    f"{emoji_text('⛔')} <b>Не удалось получить статус платежа</b>",
                    reply_markup=get_back_to_main_keyboard(),
                    parse_mode="HTML"
                )
                return
            
            status = invoice.get("status")
            
            if status == "paid":
                # Проверяем, не обработана ли уже оплата
                if deal.status != DealStatus.PENDING:
                    await callback.message.edit_text(
                        f"<b># {config.BOT_NAME}</b>\n\n"
                        f"{emoji_text('✅')} <b>Сделка уже обработана</b>",
                        reply_markup=get_back_to_main_keyboard(),
                        parse_mode="HTML"
                    )
                    return
                
                # Обновляем статус
                deal.status = DealStatus.PAID
                deal.updated_at = datetime.utcnow()
                
                # Обновляем трекер
                tracker = await payment_tracker.get_tracker_by_invoice(str(invoice_id))
                if tracker:
                    tracker.status = "completed"
                    tracker.webhook_received = True
                
                await session.commit()
                
                # Уведомляем продавца
                keyboard = InlineKeyboardMarkup(inline_keyboard=[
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
                
                await callback.bot.send_message(
                    deal.seller_id,
                    f"<b># {config.BOT_NAME}</b>\n\n"
                    f"{emoji_text('✅')} <b>Оплата получена по сделке #{deal_id}</b>",
                    reply_markup=keyboard,
                    parse_mode="HTML"
                )
                
                await callback.message.edit_text(
                    f"<b># {config.BOT_NAME}</b>\n\n"
                    f"{emoji_text('✅')} <b>Оплата подтверждена!</b>",
                    reply_markup=get_back_to_main_keyboard(),
                    parse_mode="HTML"
                )
                
            elif status == "active":
                # Время ещё есть
                keyboard = InlineKeyboardMarkup(inline_keyboard=[
                    [
                        InlineKeyboardButton(
                            text=f"{emoji_text('💎')} Оплатить",
                            url=deal.crypto_pay_url
                        )
                    ],
                    [
                        InlineKeyboardButton(
                            text=f"{emoji_text('🔄')} Проверить ещё раз",
                            callback_data=f"check_payment_{deal_id}_{invoice_id}"
                        )
                    ],
                    [
                        InlineKeyboardButton(
                            text=f"{emoji_text('❌')} Отмена",
                            callback_data=f"cancel_payment_{deal_id}"
                        )
                    ]
                ])
                
                await callback.message.edit_text(
                    f"<b># {config.BOT_NAME}</b>\n\n"
                    f"{emoji_text('⏳')} <b>Ожидание оплаты</b>\n\n"
                    f"<i>Счёт действителен 2 часа</i>",
                    reply_markup=keyboard,
                    parse_mode="HTML"
                )
                
            elif status == "expired":
                # Счёт просрочен
                if deal.status == DealStatus.PENDING:
                    deal.status = DealStatus.EXPIRED
                    await session.commit()
                
                await callback.message.edit_text(
                    f"<b># {config.BOT_NAME}</b>\n\n"
                    f"{emoji_text('⛔')} <b>Время оплаты истекло</b>",
                    reply_markup=get_back_to_main_keyboard(),
                    parse_mode="HTML"
                )
            else:
                await callback.message.edit_text(
                    f"<b># {config.BOT_NAME}</b>\n\n"
                    f"{emoji_text('⛔')} <b>Статус платежа: {status}</b>",
                    reply_markup=get_back_to_main_keyboard(),
                    parse_mode="HTML"
                )
                
        except Exception as e:
            logger.error(f"Payment check error: {e}")
            await callback.message.edit_text(
                f"{emoji_text('⛔')} <b>Ошибка проверки платежа</b>",
                reply_markup=get_back_to_main_keyboard(),
                parse_mode="HTML"
            )

@router.callback_query(F.data.startswith("cancel_payment_"))
async def cancel_payment(callback: CallbackQuery):
    """Отмена платежа"""
    deal_id = callback.data.replace("cancel_payment_", "")
    
    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(Deal).where(Deal.deal_id == deal_id)
        )
        deal = result.scalar_one_or_none()
        
        if deal and deal.status == DealStatus.PENDING:
            deal.status = DealStatus.CANCELLED
            deal.updated_at = datetime.utcnow()
            
            # Удаляем трекер если есть
            if deal.crypto_invoice_id:
                tracker = await payment_tracker.get_tracker_by_invoice(deal.crypto_invoice_id)
                if tracker:
                    await session.delete(tracker)
            
            await session.commit()
            
            # Уведомляем продавца
            try:
                await callback.bot.send_message(
                    deal.seller_id,
                    f"<b># {config.BOT_NAME}</b>\n\n"
                    f"{emoji_text('❌')} <b>Покупатель отменил оплату сделки #{deal_id}</b>",
                    parse_mode="HTML"
                )
            except:
                pass
    
    await callback.message.edit_text(
        f"{emoji_text('❌')} <b>Оплата отменена</b>",
        reply_markup=get_back_to_main_keyboard(),
        parse_mode="HTML"
    )

@router.callback_query(F.data == "ignore")
async def ignore_callback(callback: CallbackQuery):
    """Заглушка для неактивных кнопок"""
    await callback.answer()