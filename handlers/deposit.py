import asyncio
from aiogram import Router, F
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from sqlalchemy import select, func
from loguru import logger
from datetime import datetime, timedelta

from database import AsyncSessionLocal
from models import User, Deposit, DepositStatus, PaymentTracker
from keyboards import (
    get_deposit_keyboard, get_back_keyboard, ignore_keyboard,
    get_deposit_confirm_keyboard, get_deposit_withdraw_confirm_keyboard
)
from config import config
from services.crypto_pay import crypto_pay
from services.payment_tracker import payment_tracker
from validators.payment_validator import payment_validator
from utils.emoji import E

router = Router()

class DepositStates(StatesGroup):
    waiting_for_amount = State()
    waiting_for_withdraw_destination = State()
    confirming = State()

@router.callback_query(F.data == "deposits")
async def deposit_menu(callback: CallbackQuery):
    """Главное меню депозитов"""
    user_id = callback.from_user.id
    
    async with AsyncSessionLocal() as session:
        # Проверяем активный депозит
        active_deposit = await session.execute(
            select(Deposit).where(
                Deposit.user_id == user_id,
                Deposit.status == DepositStatus.ACTIVE
            )
        )
        active_deposit = active_deposit.scalar_one_or_none()
        
        # Проверяем ожидающие оплаты
        pending_deposit = await session.execute(
            select(Deposit).where(
                Deposit.user_id == user_id,
                Deposit.status == DepositStatus.PENDING_PAYMENT
            )
        )
        pending_deposit = pending_deposit.scalar_one_or_none()
        
        # Проверяем заявки на вывод
        withdrawal_pending = await session.execute(
            select(Deposit).where(
                Deposit.user_id == user_id,
                Deposit.status == DepositStatus.WITHDRAWAL_PENDING
            )
        )
        withdrawal_pending = withdrawal_pending.scalar_one_or_none()
    
    text = f"<b>{E.get('💳')} {config.BOT_NAME} | Страховые депозиты</b>\n\n"
    
    if active_deposit:
        text += f"{E.get('💰')} <b>Ваш текущий депозит:</b> {active_deposit.amount}$\n"
        text += f"{E.get('📅')} <i>Внесён: {active_deposit.created_at.strftime('%d.%m.%Y')}</i>\n\n"
    elif pending_deposit:
        text += f"{E.get('⏳')} <b>Депозит ожидает оплаты</b>\n"
        text += f"{E.get('💰')} <i>Сумма: {pending_deposit.amount}$</i>\n\n"
    elif withdrawal_pending:
        hours_passed = (datetime.utcnow() - withdrawal_pending.withdrawal_requested_at).total_seconds() / 3600
        remaining = max(0, 72 - int(hours_passed))
        text += f"{E.get('⏳')} <b>Заявка на вывод в обработке</b>\n"
        text += f"{E.get('💰')} <i>Сумма: {withdrawal_pending.amount}$</i>\n"
        text += f"{E.get('⏰')} <i>Осталось {remaining} часов до вывода</i>\n\n"
    else:
        text += f"{E.get('💎')} <i>У вас нет активного депозита</i>\n\n"
    
    text += (
        f"<b>Что такое страховой депозит?</b>\n"
        f"{E.get('🔒')} Публичное подтверждение надёжности\n"
        f"{E.get('💎')} Вносится через CryptoBot\n"
        f"{E.get('📢')} Отображается в канале\n\n"
        f"<b>Вывод депозита:</b>\n"
        f"{E.get('⏳')} Рассмотрение 72 часа\n"
        f"{E.get('💸')} Комиссия 3%\n"
        f"{E.get('👨‍💼')} Вывод администратором"
    )
    
    await callback.message.edit_text(
        text,
        reply_markup=get_deposit_keyboard(),
        parse_mode="HTML"
    )
    await callback.answer()

@router.callback_query(F.data == "deposit_add")
async def deposit_add_start(callback: CallbackQuery, state: FSMContext):
    """Начало внесения депозита"""
    user_id = callback.from_user.id
    
    async with AsyncSessionLocal() as session:
        existing = await session.execute(
            select(Deposit).where(
                Deposit.user_id == user_id,
                Deposit.status.in_([
                    DepositStatus.ACTIVE,
                    DepositStatus.PENDING_PAYMENT,
                    DepositStatus.WITHDRAWAL_PENDING
                ])
            )
        )
        if existing.scalar_one_or_none():
            await callback.answer(
                f"{E.get('⛔')} У вас уже есть активный депозит или заявка",
                show_alert=True
            )
            return
    
    await state.set_state(DepositStates.waiting_for_amount)
    await callback.message.edit_text(
        f"<b>{E.get('➕')} {config.BOT_NAME} | Внесение депозита</b>\n\n"
        f"{E.get('💰')} <b>Введите сумму депозита в USD</b>\n\n"
        f"{E.get('📌')} <i>Минимальная сумма: 10$\n"
        f"{E.get('📌')} Максимальная сумма: 10000$</i>",
        reply_markup=get_back_keyboard("deposits"),
        parse_mode="HTML"
    )
    await callback.answer()

@router.message(DepositStates.waiting_for_amount)
async def deposit_add_amount(message: Message, state: FSMContext):
    """Обработка введённой суммы"""
    try:
        amount_str = message.text.strip().replace(' ', '').replace(',', '.')
        amount = float(amount_str)
        
        is_valid, error = payment_validator.validate_deposit_amount(amount)
        if not is_valid:
            await message.answer(
                f"{E.get('⛔')} <b>{error}</b>",
                reply_markup=get_back_keyboard("deposits"),
                parse_mode="HTML"
            )
            return
            
    except ValueError:
        await message.answer(
            f"{E.get('⛔')} <b>Введите число от 10 до 10000</b>",
            reply_markup=get_back_keyboard("deposits"),
            parse_mode="HTML"
        )
        return
    
    await state.update_data(amount=amount)
    
    text = (
        f"<b>{E.get('✅')} {config.BOT_NAME} | Подтверждение</b>\n\n"
        f"{E.get('💰')} <b>Сумма депозита:</b> {amount}$\n"
        f"{E.get('💸')} <b>Комиссия при выводе:</b> 3%\n"
        f"{E.get('💎')} <b>К получению при выводе:</b> {(amount * 0.97):.2f}$\n\n"
        f"{E.get('❓')} <i>Подтвердите внесение депозита</i>"
    )
    
    await state.set_state(DepositStates.confirming)
    await message.answer(
        text,
        reply_markup=get_deposit_confirm_keyboard(amount),
        parse_mode="HTML"
    )

@router.callback_query(F.data.startswith("deposit_confirm_"))
async def deposit_confirm(callback: CallbackQuery, state: FSMContext):
    """Подтверждение и создание инвойса"""
    amount = float(callback.data.replace("deposit_confirm_", ""))
    user_id = callback.from_user.id
    username = callback.from_user.username or f"user_{user_id}"
    
    await callback.message.edit_text(
        f"{E.get('⏳')} <b>Создаю счёт для оплаты...</b>",
        reply_markup=ignore_keyboard,
        parse_mode="HTML"
    )
    
    invoice = await crypto_pay.create_invoice(
        amount=amount,
        description=f"Страховой депозит от @{username}",
        payload=f"deposit_{user_id}_{int(datetime.utcnow().timestamp())}",
        expired_in=3600
    )
    
    if not invoice or not invoice.get("ok"):
        await callback.message.edit_text(
            f"{E.get('⛔')} <b>Ошибка при создании счёта</b>",
            reply_markup=get_back_keyboard("deposits"),
            parse_mode="HTML"
        )
        await state.clear()
        return
    
    invoice_data = invoice["result"]
    
    async with AsyncSessionLocal() as session:
        # Проверяем ещё раз
        existing = await session.execute(
            select(Deposit).where(
                Deposit.user_id == user_id,
                Deposit.status == DepositStatus.ACTIVE
            )
        )
        if existing.scalar_one_or_none():
            await callback.message.edit_text(
                f"{E.get('⛔')} <b>У вас уже есть активный депозит</b>",
                reply_markup=get_back_keyboard("deposits"),
                parse_mode="HTML"
            )
            await state.clear()
            return
        
        deposit = Deposit(
            user_id=user_id,
            amount=amount,
            status=DepositStatus.PENDING_PAYMENT,
            crypto_invoice_id=str(invoice_data['invoice_id'])
        )
        session.add(deposit)
        await session.commit()
        await session.refresh(deposit)
        
        await payment_tracker.create_tracker(
            payment_type="deposit",
            payment_id=str(deposit.id),
            invoice_id=str(invoice_data['invoice_id']),
            user_id=user_id,
            amount=amount,
            expires_in=3600
        )
    
    # ВАЖНО: Запускаем фоновую проверку оплаты
    asyncio.create_task(
        check_deposit_payment(
            callback.bot, deposit.id, invoice_data['invoice_id'],
            user_id, amount, username
        )
    )
    
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(
            text="💎 Оплатить через CryptoBot",
            url=invoice_data['pay_url']
        )],
        [InlineKeyboardButton(
            text="◀️ Назад",
            callback_data="deposits"
        )]
    ])
    
    await callback.message.edit_text(
        f"<b>{E.get('💰')} {config.BOT_NAME} | Оплата депозита</b>\n\n"
        f"{E.get('💎')} <b>Сумма к оплате:</b> {amount}$\n"
        f"{E.get('⏳')} <b>Срок действия:</b> 1 час\n\n"
        f"{E.get('✅')} <i>После оплаты депозит будет активирован</i>",
        reply_markup=keyboard,
        parse_mode="HTML"
    )
    
    await state.clear()

async def check_deposit_payment(bot, deposit_id: int, invoice_id: str, user_id: int, amount: float, username: str):
    """Фоновая проверка оплаты депозита"""
    for attempt in range(60):  # 60 попыток * 10 сек = 10 минут
        await asyncio.sleep(10)
        
        try:
            status = await crypto_pay.get_invoice_status(int(invoice_id))
            
            if status == "paid":
                # Депозит оплачен
                async with AsyncSessionLocal() as session:
                    deposit = await session.execute(
                        select(Deposit).where(Deposit.id == deposit_id)
                    )
                    deposit = deposit.scalar_one()
                    
                    if deposit.status == DepositStatus.PENDING_PAYMENT:
                        deposit.status = DepositStatus.ACTIVE
                        await session.commit()
                        
                        # Публикуем в канал
                        if config.DEPOSIT_CHANNEL_ID and config.DEPOSIT_CHANNEL_ID != 0:
                            try:
                                post_text = (
                                    f"{E.get('🔒')} <b>СТРАХОВОЙ ДЕПОЗИТ</b>\n\n"
                                    f"Пользователь @{username} внёс страховой депозит "
                                    f"в размере <b>{amount}$</b>\n\n\n"
                                    f"#{username} #депозит"
                                )
                                await bot.send_message(
                                    config.DEPOSIT_CHANNEL_ID,
                                    post_text,
                                    parse_mode="HTML"
                                )
                            except Exception as e:
                                logger.error(f"Failed to publish deposit: {e}")
                        
                        # Уведомляем пользователя
                        await bot.send_message(
                            user_id,
                            f"<b>{E.get('✅')} {config.BOT_NAME} | Депозит</b>\n\n"
                            f"{E.get('💰')} <b>Ваш депозит {amount}$ успешно оплачен!</b>\n\n"
                            f"{E.get('📢')} <i>Депозит опубликован в канале</i>",
                            parse_mode="HTML"
                        )
                        
                        logger.info(f"Deposit {deposit_id} paid by user {user_id}")
                break
                
            elif status == "expired":
                # Инвойс просрочен - удаляем депозит
                async with AsyncSessionLocal() as session:
                    deposit = await session.execute(
                        select(Deposit).where(Deposit.id == deposit_id)
                    )
                    deposit = deposit.scalar_one()
                    
                    if deposit.status == DepositStatus.PENDING_PAYMENT:
                        await session.delete(deposit)
                        await session.commit()
                        
                        await bot.send_message(
                            user_id,
                            f"<b>{E.get('⛔')} {config.BOT_NAME} | Депозит</b>\n\n"
                            f"{E.get('⏳')} <b>Время оплаты депозита истекло</b>",
                            parse_mode="HTML"
                        )
                break
                
        except Exception as e:
            logger.error(f"Error checking deposit payment: {e}")
            continue

@router.callback_query(F.data == "deposit_withdraw")
async def deposit_withdraw_start(callback: CallbackQuery, state: FSMContext):
    """Начало вывода депозита"""
    user_id = callback.from_user.id
    
    async with AsyncSessionLocal() as session:
        deposit = await session.execute(
            select(Deposit).where(
                Deposit.user_id == user_id,
                Deposit.status == DepositStatus.ACTIVE
            )
        )
        deposit = deposit.scalar_one_or_none()
        
        if not deposit:
            await callback.answer(
                f"{E.get('⛔')} У вас нет активного депозита",
                show_alert=True
            )
            return
        
        pending = await session.execute(
            select(Deposit).where(
                Deposit.user_id == user_id,
                Deposit.status == DepositStatus.WITHDRAWAL_PENDING
            )
        )
        if pending.scalar_one_or_none():
            await callback.answer(
                f"{E.get('⛔')} У вас уже есть активная заявка на вывод",
                show_alert=True
            )
            return
        
        await state.update_data(deposit_id=deposit.id, amount=deposit.amount)
    
    await state.set_state(DepositStates.waiting_for_withdraw_destination)
    await callback.message.edit_text(
        f"<b>{E.get('➖')} {config.BOT_NAME} | Вывод депозита</b>\n\n"
        f"{E.get('💰')} <b>Сумма депозита:</b> {deposit.amount}$\n"
        f"{E.get('💸')} <b>К получению:</b> {(deposit.amount * 0.97):.2f}$\n\n"
        f"{E.get('📤')} <b>Введите реквизиты для вывода:</b>\n"
        f"{E.get('💳')} <i>Счёт CryptoBot или USDT (TRC20)</i>",
        reply_markup=get_back_keyboard("deposits"),
        parse_mode="HTML"
    )
    await callback.answer()

@router.message(DepositStates.waiting_for_withdraw_destination)
async def deposit_withdraw_destination(message: Message, state: FSMContext):
    """Обработка реквизитов для вывода"""
    destination = message.text.strip()
    
    is_valid, error = payment_validator.validate_withdraw_destination(destination)
    if not is_valid:
        await message.answer(
            f"{E.get('⛔')} <b>{error}</b>",
            reply_markup=get_back_keyboard("deposits"),
            parse_mode="HTML"
        )
        return
    
    data = await state.get_data()
    deposit_id = data['deposit_id']
    amount = data['amount']
    
    text = (
        f"<b>{E.get('✅')} {config.BOT_NAME} | Подтверждение вывода</b>\n\n"
        f"{E.get('💰')} <b>Сумма депозита:</b> {amount}$\n"
        f"{E.get('💸')} <b>К получению:</b> {(amount * 0.97):.2f}$\n"
        f"{E.get('📤')} <b>Реквизиты:</b> <code>{destination}</code>\n\n"
        f"{E.get('⏳')} <i>Вывод будет доступен через 72 часа</i>"
    )
    
    await state.update_data(destination=destination)
    await message.answer(
        text,
        reply_markup=get_deposit_withdraw_confirm_keyboard(deposit_id),
        parse_mode="HTML"
    )

@router.callback_query(F.data.startswith("withdraw_confirm_"))
async def deposit_withdraw_confirm(callback: CallbackQuery, state: FSMContext):
    """Подтверждение вывода депозита"""
    deposit_id = int(callback.data.replace("withdraw_confirm_", ""))
    user_id = callback.from_user.id
    username = callback.from_user.username or f"user_{user_id}"
    
    data = await state.get_data()
    destination = data.get('destination')
    
    if not destination:
        await callback.answer(f"{E.get('⛔')} Ошибка данных", show_alert=True)
        await state.clear()
        return
    
    await callback.message.edit_text(
        f"{E.get('⏳')} <b>Обрабатываю запрос...</b>",
        reply_markup=ignore_keyboard,
        parse_mode="HTML"
    )
    
    async with AsyncSessionLocal() as session:
        deposit = await session.execute(
            select(Deposit).where(Deposit.id == deposit_id)
        )
        deposit = deposit.scalar_one_or_none()
        
        if not deposit or deposit.user_id != user_id or deposit.status != DepositStatus.ACTIVE:
            await callback.message.edit_text(
                f"{E.get('⛔')} <b>Депозит не найден или уже обработан</b>",
                reply_markup=get_back_keyboard("deposits"),
                parse_mode="HTML"
            )
            await state.clear()
            return
        
        deposit.status = DepositStatus.WITHDRAWAL_PENDING
        deposit.withdrawal_requested_at = datetime.utcnow()
        deposit.withdrawal_destination = destination
        
        await session.commit()
    
    # Публикуем в канал
    if config.DEPOSIT_CHANNEL_ID and config.DEPOSIT_CHANNEL_ID != 0:
        try:
            hours_72 = (datetime.utcnow() + timedelta(hours=72)).strftime('%d.%m.%Y %H:%M')
            
            post_text = (
                f"{E.get('⏳')} <b>ЗАПРОС НА ВЫВОД ДЕПОЗИТА</b>\n\n"
                f"{E.get('👤')} Пользователь @{username} подал заявку на вывод средств\n"
                f"{E.get('💰')} из своего страхового депозита в размере <b>{deposit.amount}$</b>\n\n"
                f"{E.get('⚠️')} Если у кого-то остались незавершённые сделки с данным человеком,\n"
                f"просьба отписать @{config.SUPPORT_USERNAME}\n\n"
                f"{E.get('⏰')} <b>Срок рассмотрения:</b> до {hours_72}\n"
                f"{E.get('💳')} <b>Реквизиты:</b> <code>{destination}</code>\n\n"
                f"#{username} #вывод"
            )
            
            await callback.bot.send_message(
                config.DEPOSIT_CHANNEL_ID,
                post_text,
                parse_mode="HTML"
            )
        except Exception as e:
            logger.error(f"Failed to publish withdrawal post: {e}")
    
    await callback.message.edit_text(
        f"<b>{E.get('✅')} {config.BOT_NAME} | Заявка принята</b>\n\n"
        f"{E.get('💰')} <b>Сумма:</b> {deposit.amount}$\n"
        f"{E.get('💸')} <b>К получению:</b> {(deposit.amount * 0.97):.2f}$\n"
        f"{E.get('⏳')} <i>Срок рассмотрения: 72 часа</i>",
        reply_markup=get_deposit_keyboard(),
        parse_mode="HTML"
    )
    await state.clear()

@router.callback_query(F.data == "deposit_list")
async def deposit_list(callback: CallbackQuery):
    """Переход в канал с депозитами"""
    channel_id = config.DEPOSIT_CHANNEL_ID
    
    if not channel_id or channel_id == 0:
        await callback.answer(
            f"{E.get('⛔')} Канал депозитов не настроен",
            show_alert=True
        )
        return
    
    try:
        chat = await callback.bot.get_chat(channel_id)
        
        if chat.username:
            invite_link = f"https://t.me/{chat.username}"
        else:
            invite_link = await chat.export_invite_link()
        
        # ИСПРАВЛЕНО: используем обычные эмодзи для кнопок!
        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(
                text="📢 Перейти в канал",
                url=invite_link
            )],
            [InlineKeyboardButton(
                text="◀️ Назад",
                callback_data="deposits"
            )]
        ])
        
        await callback.message.edit_text(
            f"<b>{E.get('📋')} {config.BOT_NAME} | Актуальные депозиты</b>\n\n"
            f"{E.get('💰')} <i>Все депозиты публикуются в канале</i>",
            reply_markup=keyboard,
            parse_mode="HTML"
        )
    except Exception as e:
        logger.error(f"Failed to get channel link: {e}")
        await callback.answer(
            f"{E.get('⛔')} Не удалось получить ссылку на канал",
            show_alert=True
        )