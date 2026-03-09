import asyncio
from aiogram import Router, F
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.fsm.context import FSMContext
from sqlalchemy import select, update
from sqlalchemy.orm import joinedload
from loguru import logger
from datetime import datetime, timedelta

from database import AsyncSessionLocal
from models import User, Deal, DealStatus, AdminSetting, UserBalance, PaymentTracker
from states.deal_states import DealStates
from keyboards import (
    get_main_keyboard, get_deal_role_keyboard, get_deal_navigation_keyboard,
    get_deal_confirm_keyboard, get_back_to_main_keyboard, ignore_keyboard,
    get_payment_keyboard, get_deal_action_keyboard, get_goods_sent_keyboard,
    get_confirm_receipt_keyboard
)
from config import config
from utils.helpers import generate_deal_id, get_commission_amount
from services.crypto_pay import crypto_pay
from services.payment_tracker import payment_tracker
from utils.emoji import E

router = Router()

# Кэш для комиссии
_commission_cache = None
_commission_cache_time = None

async def get_current_commission(session) -> float:
    """Получает актуальную комиссию с кэшированием"""
    global _commission_cache, _commission_cache_time
    
    now = datetime.utcnow()
    
    if (_commission_cache is None or 
        _commission_cache_time is None or 
        (now - _commission_cache_time).seconds > 300):
        
        settings_result = await session.execute(
            select(AdminSetting).order_by(AdminSetting.id.desc()).limit(1)
        )
        settings = settings_result.scalar_one_or_none()
        _commission_cache = settings.commission_percent if settings else config.COMMISSION_PERCENT
        _commission_cache_time = now
    
    return _commission_cache

@router.callback_query(F.data == "create_deal")
async def create_deal_start(callback: CallbackQuery, state: FSMContext):
    """Начало создания сделки"""
    user_id = callback.from_user.id
    
    async with AsyncSessionLocal() as session:
        # Получаем комиссию
        result = await session.execute(
            select(AdminSetting).order_by(AdminSetting.id.desc()).limit(1)
        )
        settings = result.scalar_one_or_none()
        commission = settings.commission_percent if settings else config.COMMISSION_PERCENT
    
    text = (
        f"<b>{E.get('⚡')} {config.BOT_NAME} | Создание сделки</b>\n\n"
        f"{E.get('💰')} <b>Текущая комиссия:</b> {commission}%\n"
        f"{E.get('🆔')} <b>Ваш ID:</b> <code>{user_id}</code>\n\n"
        f"{E.get('👇')} <b>Шаг 1/4 - Кем вы выступаете?</b>"
    )
    
    await state.set_state(DealStates.choosing_role)
    await callback.message.edit_text(
        text,
        reply_markup=get_deal_role_keyboard(),
        parse_mode="HTML"
    )
    await callback.answer()

@router.callback_query(F.data.startswith("deal_role_"))
async def process_role(callback: CallbackQuery, state: FSMContext):
    """Выбор роли"""
    role = callback.data.replace("deal_role_", "")
    
    await state.update_data(role=role)
    await state.set_state(DealStates.entering_username)
    
    if role == "buyer":
        text = (
            f"<b>{E.get('⚡')} {config.BOT_NAME} | Создание сделки</b>\n\n"
            f"{E.get('👤')} <b>Шаг 2/4 - Введите @username продавца</b>"
        )
    else:
        text = (
            f"<b>{E.get('⚡')} {config.BOT_NAME} | Создание сделки</b>\n\n"
            f"{E.get('👤')} <b>Шаг 2/4 - Введите @username покупателя</b>"
        )
    
    await callback.message.edit_text(
        text,
        reply_markup=get_deal_navigation_keyboard(2),
        parse_mode="HTML"
    )
    await callback.answer()

@router.message(DealStates.entering_username)
async def process_username(message: Message, state: FSMContext):
    """Обработка введённого username"""
    username = message.text.strip()
    
    if username.startswith('@'):
        username = username[1:]
    
    if not username or len(username) < 3:
        await message.answer(
            f"{E.get('⛔')} <b>Некорректный username</b>",
            reply_markup=get_deal_navigation_keyboard(2),
            parse_mode="HTML"
        )
        return
    
    await state.update_data(second_party_username=username)
    await state.set_state(DealStates.entering_amount)
    
    text = (
        f"<b>{E.get('⚡')} {config.BOT_NAME} | Создание сделки</b>\n\n"
        f"{E.get('💰')} <b>Шаг 3/4 - Введите сумму сделки в USD</b>\n\n"
        f"{E.get('📌')} <i>Минимальная сумма: 1$</i>"
    )
    
    await message.answer(
        text,
        reply_markup=get_deal_navigation_keyboard(3),
        parse_mode="HTML"
    )

@router.message(DealStates.entering_amount)
async def process_amount(message: Message, state: FSMContext):
    """Обработка введённой суммы"""
    try:
        amount_str = message.text.strip().replace(' ', '').replace(',', '.')
        amount = float(amount_str)
        
        if amount < 0.01:
            raise ValueError("Сумма меньше 1$")
            
    except ValueError:
        await message.answer(
            f"{E.get('⛔')} <b>Введите число больше 1</b>",
            reply_markup=get_deal_navigation_keyboard(3),
            parse_mode="HTML"
        )
        return
    
    await state.update_data(amount=amount)
    await state.set_state(DealStates.entering_description)
    
    text = (
        f"<b>{E.get('⚡')} {config.BOT_NAME} | Создание сделки</b>\n\n"
        f"{E.get('📝')} <b>Шаг 4/4 - Введите описание сделки</b>"
    )
    
    await message.answer(
        text,
        reply_markup=get_deal_navigation_keyboard(4),
        parse_mode="HTML"
    )

@router.message(DealStates.entering_description)
async def process_description(message: Message, state: FSMContext):
    """Обработка описания"""
    description = message.text.strip()
    
    if len(description) < 5:
        await message.answer(
            f"{E.get('⛔')} <b>Слишком короткое описание</b>",
            reply_markup=get_deal_navigation_keyboard(4),
            parse_mode="HTML"
        )
        return
    
    await state.update_data(description=description)
    await state.set_state(DealStates.confirming)
    
    data = await state.get_data()
    
    async with AsyncSessionLocal() as session:
        commission = await get_current_commission(session)
    
    text = (
        f"<b>{E.get('✅')} {config.BOT_NAME} | Подтверждение сделки</b>\n\n"
        f"{E.get('👤')} <b>Роль:</b> {'Покупатель' if data['role'] == 'buyer' else 'Продавец'}\n"
        f"{E.get('👥')} <b>Вторая сторона:</b> @{data['second_party_username']}\n"
        f"{E.get('💰')} <b>Сумма:</b> {data['amount']:.2f}$\n"
        f"{E.get('📝')} <b>Описание:</b> {data['description']}\n"
        f"{E.get('⚙️')} <b>Комиссия:</b> {commission}%\n\n"
        f"{E.get('❓')} <i>Проверьте данные и подтвердите</i>"
    )
    
    await message.answer(
        text,
        reply_markup=get_deal_confirm_keyboard(),
        parse_mode="HTML"
    )

@router.callback_query(F.data == "deal_confirm")
async def confirm_deal(callback: CallbackQuery, state: FSMContext):
    """Подтверждение создания сделки"""
    await callback.message.edit_text(
        f"{E.get('⏳')} <b>Создаю сделку...</b>",
        reply_markup=ignore_keyboard,
        parse_mode="HTML"
    )
    
    data = await state.get_data()
    creator_id = callback.from_user.id
    creator_username = callback.from_user.username
    
    if data['role'] == 'buyer':
        buyer_id = creator_id
        seller_username = data['second_party_username']
    else:
        seller_id = creator_id
        buyer_username = data['second_party_username']
    
    async with AsyncSessionLocal() as session:
        if data['role'] == 'buyer':
            result = await session.execute(
                select(User).where(User.username == seller_username)
            )
            seller = result.scalar_one_or_none()
            
            if not seller:
                await callback.message.edit_text(
                    f"{E.get('⛔')} <b>Пользователь @{seller_username} не найден</b>",
                    reply_markup=get_back_to_main_keyboard(),
                    parse_mode="HTML"
                )
                await state.clear()
                return
            
            seller_id = seller.tg_id
            buyer_id = creator_id
            
        else:
            result = await session.execute(
                select(User).where(User.username == buyer_username)
            )
            buyer = result.scalar_one_or_none()
            
            if not buyer:
                await callback.message.edit_text(
                    f"{E.get('⛔')} <b>Пользователь @{buyer_username} не найден</b>",
                    reply_markup=get_back_to_main_keyboard(),
                    parse_mode="HTML"
                )
                await state.clear()
                return
            
            buyer_id = buyer.tg_id
            seller_id = creator_id
        
        deal_id = generate_deal_id()
        
        new_deal = Deal(
            deal_id=deal_id,
            buyer_id=buyer_id,
            seller_id=seller_id,
            amount=data['amount'],
            description=data['description'],
            status=DealStatus.PENDING
        )
        
        session.add(new_deal)
        await session.commit()
        
        logger.info(f"Deal created: {deal_id}")
    
    await callback.message.edit_text(
        f"<b>{E.get('✅')} {config.BOT_NAME}</b>\n\n"
        f"{E.get('📦')} <b>Предложение отправлено!</b>\n\n"
        f"{E.get('⏳')} <i>Ожидайте ответа</i>",
        reply_markup=get_back_to_main_keyboard(),
        parse_mode="HTML"
    )
    
    second_party_id = seller_id if data['role'] == 'buyer' else buyer_id
    
    try:
        await callback.bot.send_message(
            second_party_id,
            f"<b>{E.get('⚡')} {config.BOT_NAME}</b>\n\n"
            f"{E.get('📦')} <b>Новое предложение сделки!</b>\n\n"
            f"{E.get('👤')} <b>От:</b> @{creator_username}\n"
            f"{E.get('💰')} <b>Сумма:</b> {data['amount']:.2f}$\n"
            f"{E.get('📝')} <b>Описание:</b> {data['description']}\n\n"
            f"{E.get('❓')} <i>Выберите действие:</i>",
            reply_markup=get_deal_action_keyboard(deal_id, data['role']),
            parse_mode="HTML"
        )
    except Exception as e:
        logger.error(f"Failed to notify second party: {e}")
    
    await state.clear()

@router.callback_query(F.data.startswith("deal_accept_"))
async def accept_deal(callback: CallbackQuery):
    """Принятие сделки"""
    deal_id = callback.data.replace("deal_accept_", "")
    
    await callback.message.edit_text(
        f"{E.get('⏳')} <b>Обрабатываю сделку...</b>",
        reply_markup=ignore_keyboard,
        parse_mode="HTML"
    )
    
    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(Deal)
            .options(joinedload(Deal.buyer), joinedload(Deal.seller))
            .where(Deal.deal_id == deal_id)
        )
        deal = result.scalar_one_or_none()
        
        if not deal:
            await callback.message.edit_text(
                f"{E.get('⛔')} <b>Сделка не найдена</b>",
                reply_markup=get_back_to_main_keyboard(),
                parse_mode="HTML"
            )
            return
        
        if deal.status != DealStatus.PENDING:
            await callback.message.edit_text(
                f"{E.get('⛔')} <b>Сделка уже обработана</b>",
                reply_markup=get_back_to_main_keyboard(),
                parse_mode="HTML"
            )
            return
        
        # ИСПРАВЛЕНО: используем crypto_pay.create_invoice
        invoice = await crypto_pay.create_invoice(
            amount=deal.amount,
            description=f"Оплата сделки {deal_id}",
            payload=f"deal_{deal_id}",
            expired_in=7200
        )
        
        if not invoice or not invoice.get("ok"):
            await callback.message.edit_text(
                f"{E.get('⛔')} <b>Ошибка при создании счёта</b>",
                reply_markup=get_back_to_main_keyboard(),
                parse_mode="HTML"
            )
            return
        
        invoice_data = invoice["result"]
        
        deal.crypto_invoice_id = str(invoice_data['invoice_id'])
        deal.crypto_pay_url = invoice_data['pay_url']
        
        # ИСПРАВЛЕНО: проверяем, что payment_tracker существует
        try:
            await payment_tracker.create_tracker(
                payment_type="deal",
                payment_id=deal_id,
                invoice_id=str(invoice_data['invoice_id']),
                user_id=deal.buyer_id,
                amount=deal.amount,
                expires_in=7200
            )
        except Exception as e:
            logger.error(f"Payment tracker error: {e}")
        
        await session.commit()
        
        # ИСПРАВЛЕНО: используем обычные эмодзи для кнопок
        from keyboards import get_payment_keyboard
        payment_keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(
                text="💎 Оплатить через CryptoBot",
                url=invoice_data['pay_url']
            )],
            [InlineKeyboardButton(
                text="🔄 Проверить оплату",
                callback_data=f"check_payment_{deal_id}"
            )],
            [InlineKeyboardButton(
                text="❌ Отмена",
                callback_data=f"cancel_payment_{deal_id}"
            )]
        ])
        
        await callback.bot.send_message(
            deal.buyer_id,
            f"<b>{E.get('💰')} {config.BOT_NAME} | Оплата</b>\n\n"
            f"{E.get('📦')} <b>Сделка #{deal_id}</b>\n"
            f"{E.get('💰')} <b>Сумма:</b> {deal.amount:.2f}$\n"
            f"{E.get('👤')} <b>Продавец:</b> @{deal.seller.username}\n\n"
            f"{E.get('⏳')} <i>Счёт действителен 2 часа</i>",
            reply_markup=payment_keyboard,
            parse_mode="HTML"
        )
        
        await callback.bot.send_message(
            deal.seller_id,
            f"<b>{E.get('✅')} {config.BOT_NAME}</b>\n\n"
            f"{E.get('📦')} <b>Сделка #{deal_id} принята</b>\n\n"
            f"{E.get('⏳')} <i>Ожидайте оплаты от покупателя</i>",
            parse_mode="HTML"
        )
        
        await callback.message.edit_text(
            f"<b>{E.get('✅')} {config.BOT_NAME}</b>\n\n"
            f"{E.get('📦')} <b>Вы приняли сделку #{deal_id}</b>",
            parse_mode="HTML"
        )
    await callback.answer()

@router.callback_query(F.data.startswith("deal_reject_"))
async def reject_deal(callback: CallbackQuery):
    """Отклонение сделки"""
    deal_id = callback.data.replace("deal_reject_", "")
    
    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(Deal).where(Deal.deal_id == deal_id)
        )
        deal = result.scalar_one_or_none()
        
        if deal and deal.status == DealStatus.PENDING:
            deal.status = DealStatus.CANCELLED
            await session.commit()
    
    await callback.message.edit_text(
        f"<b>{E.get('❌')} {config.BOT_NAME}</b>\n\n"
        f"{E.get('📦')} <b>Сделка #{deal_id} отклонена</b>",
        parse_mode="HTML"
    )
    await callback.answer()

@router.callback_query(F.data.startswith("check_payment_"))
async def check_payment(callback: CallbackQuery):
    """Проверка оплаты"""
    deal_id = callback.data.replace("check_payment_", "")
    
    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(Deal).where(Deal.deal_id == deal_id)
        )
        deal = result.scalar_one_or_none()
        
        if not deal:
            await callback.answer(f"{E.get('⛔')} Сделка не найдена", show_alert=True)
            return
        
        if deal.status == DealStatus.PAID:
            await callback.answer(f"{E.get('✅')} Сделка уже оплачена", show_alert=True)
            return
        
        if deal.crypto_invoice_id:
            status = await crypto_pay.get_invoice_status(int(deal.crypto_invoice_id))
            
            if status == "paid":
                deal.status = DealStatus.PAID
                await session.commit()
                
                await callback.bot.send_message(
                    deal.seller_id,
                    f"<b>{E.get('✅')} {config.BOT_NAME}</b>\n\n"
                    f"{E.get('💰')} <b>Оплата получена по сделке #{deal_id}</b>",
                    reply_markup=get_goods_sent_keyboard(deal_id),
                    parse_mode="HTML"
                )
                
                await callback.message.edit_text(
                    f"<b>{E.get('✅')} {config.BOT_NAME}</b>\n\n"
                    f"{E.get('💰')} <b>Оплата подтверждена!</b>",
                    parse_mode="HTML"
                )
            else:
                await callback.answer(f"{E.get('⏳')} Ожидание оплаты", show_alert=True)
    
    await callback.answer()

@router.callback_query(F.data.startswith("deal_goods_sent_"))
async def goods_sent(callback: CallbackQuery):
    """Продавец отправил товар"""
    deal_id = callback.data.replace("deal_goods_sent_", "")
    
    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(Deal).options(joinedload(Deal.buyer)).where(Deal.deal_id == deal_id)
        )
        deal = result.scalar_one_or_none()
        
        if not deal or deal.status != DealStatus.PAID:
            await callback.answer(f"{E.get('⛔')} Сделку нельзя подтвердить", show_alert=True)
            return
        
        deal.status = DealStatus.GOODS_SENT
        await session.commit()
        
        await callback.bot.send_message(
            deal.buyer_id,
            f"<b>{E.get('📦')} {config.BOT_NAME}</b>\n\n"
            f"{E.get('✅')} <b>Продавец отправил товар</b>",
            reply_markup=get_confirm_receipt_keyboard(deal_id),
            parse_mode="HTML"
        )
    
    await callback.message.edit_text(
        f"<b>{E.get('✅')} {config.BOT_NAME}</b>\n\n"
        f"{E.get('📦')} <b>Статус обновлён: товар передан</b>",
        parse_mode="HTML"
    )
    await callback.answer()

@router.callback_query(F.data.startswith("deal_confirm_receipt_"))
async def confirm_receipt(callback: CallbackQuery):
    """Покупатель подтвердил получение"""
    deal_id = callback.data.replace("deal_confirm_receipt_", "")
    
    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(Deal)
            .options(joinedload(Deal.seller).joinedload(Deal.seller.balance))
            .where(Deal.deal_id == deal_id)
        )
        deal = result.scalar_one_or_none()
        
        if not deal or deal.status != DealStatus.GOODS_SENT:
            await callback.answer(f"{E.get('⛔')} Сделку нельзя подтвердить", show_alert=True)
            return
        
        commission_percent = await get_current_commission(session)
        commission = deal.amount * (commission_percent / 100)
        seller_gets = deal.amount - commission
        
        balance_result = await session.execute(
            select(UserBalance).where(UserBalance.user_id == deal.seller_id)
        )
        balance = balance_result.scalar_one_or_none()
        
        if not balance:
            balance = UserBalance(
                user_id=deal.seller_id,
                balance=0,
                total_earned=0,
                total_withdrawn=0
            )
            session.add(balance)
        
        balance.balance += seller_gets
        balance.total_earned += seller_gets
        
        deal.status = DealStatus.CONFIRMED
        deal.completed_at = datetime.utcnow()
        
        await session.commit()
    
    await callback.bot.send_message(
        deal.seller_id,
        f"<b>{E.get('✅')} {config.BOT_NAME}</b>\n\n"
        f"{E.get('💰')} <b>Сделка #{deal_id} завершена</b>\n"
        f"{E.get('💵')} <b>К получению:</b> {seller_gets:.2f}$",
        parse_mode="HTML"
    )
    
    await callback.bot.send_message(
        deal.buyer_id,
        f"<b>{E.get('✅')} {config.BOT_NAME}</b>\n\n"
        f"{E.get('📦')} <b>Сделка #{deal_id} успешно завершена!</b>",
        parse_mode="HTML"
    )
    
    await callback.message.edit_text(
        f"<b>{E.get('✅')} {config.BOT_NAME}</b>\n\n"
        f"{E.get('📦')} <b>Сделка #{deal_id} завершена</b>",
        parse_mode="HTML"
    )
    await callback.answer()

@router.callback_query(F.data.startswith("deal_dispute_"))
async def open_dispute(callback: CallbackQuery):
    """Открытие спора"""
    deal_id = callback.data.replace("deal_dispute_", "")
    
    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(Deal).where(Deal.deal_id == deal_id)
        )
        deal = result.scalar_one_or_none()
        
        if deal:
            deal.status = DealStatus.DISPUTE
            await session.commit()
    
    await callback.message.edit_text(
        f"<b>{E.get('⚖️')} {config.BOT_NAME}</b>\n\n"
        f"{E.get('🚩')} <b>Спор по сделке #{deal_id} открыт</b>",
        parse_mode="HTML"
    )
    await callback.answer()

@router.callback_query(F.data.startswith("deal_back_"))
async def deal_back(callback: CallbackQuery, state: FSMContext):
    """Навигация назад"""
    step = int(callback.data.replace("deal_back_", ""))
    
    if step == 2:
        await state.set_state(DealStates.choosing_role)
        text = f"<b>{E.get('⚡')} {config.BOT_NAME}</b>\n\n{E.get('👇')} <b>Кем вы выступаете?</b>"
        await callback.message.edit_text(
            text,
            reply_markup=get_deal_role_keyboard(),
            parse_mode="HTML"
        )
    elif step == 3:
        await state.set_state(DealStates.entering_username)
        text = f"<b>{E.get('⚡')} {config.BOT_NAME}</b>\n\n{E.get('👤')} <b>Введите @username</b>"
        await callback.message.edit_text(
            text,
            reply_markup=get_deal_navigation_keyboard(2),
            parse_mode="HTML"
        )
    elif step == 4:
        await state.set_state(DealStates.entering_amount)
        text = f"<b>{E.get('⚡')} {config.BOT_NAME}</b>\n\n{E.get('💰')} <b>Введите сумму</b>"
        await callback.message.edit_text(
            text,
            reply_markup=get_deal_navigation_keyboard(3),
            parse_mode="HTML"
        )
    
    await callback.answer()

@router.callback_query(F.data == "deal_edit")
async def deal_edit(callback: CallbackQuery, state: FSMContext):
    """Редактирование сделки"""
    await state.set_state(DealStates.entering_username)
    
    text = f"<b>{E.get('✏️')} {config.BOT_NAME} | Редактирование</b>\n\n{E.get('👤')} <b>Введите @username</b>"
    
    await callback.message.edit_text(
        text,
        reply_markup=get_deal_navigation_keyboard(2),
        parse_mode="HTML"
    )
    await callback.answer()

@router.callback_query(F.data == "deal_cancel")
async def deal_cancel(callback: CallbackQuery, state: FSMContext):
    """Отмена создания сделки"""
    await state.clear()
    await callback.message.edit_text(
        f"{E.get('❌')} <b>Создание сделки отменено</b>",
        reply_markup=get_back_to_main_keyboard(),
        parse_mode="HTML"
    )
    await callback.answer()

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
            await session.commit()
    
    await callback.message.edit_text(
        f"{E.get('❌')} <b>Оплата отменена</b>",
        reply_markup=get_back_to_main_keyboard(),
        parse_mode="HTML"
    )
    await callback.answer()