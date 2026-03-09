from aiogram import Router, F
from aiogram.types import Message, CallbackQuery
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from sqlalchemy import select, func, desc
from sqlalchemy.orm import joinedload
from loguru import logger
from datetime import datetime, timedelta

from database import AsyncSessionLocal
from models import (
    User, Deal, DealStatus, RequiredChannel, AdminSetting,
    WithdrawRequest, Deposit, DepositStatus, PaymentTracker
)
from keyboards import get_admin_keyboard, get_back_to_main_keyboard, ignore_keyboard
from config import config
from utils.emoji import E
from utils.helpers import format_datetime

router = Router()

class AdminStates(StatesGroup):
    waiting_for_channel = State()
    waiting_for_commission = State()

def is_admin(user_id: int) -> bool:
    return user_id in config.ADMIN_IDS

@router.callback_query(F.data == "admin_panel")
@router.message(Command("admin"))
async def admin_panel(event: Message | CallbackQuery):
    """Админ-панель"""
    user_id = event.from_user.id if isinstance(event, Message) else event.from_user.id
    
    if not is_admin(user_id):
        if isinstance(event, CallbackQuery):
            await event.answer(f"{E.get('⛔')} Нет доступа", show_alert=True)
        return
    
    text = f"<b>{E.get('⚙️')} {config.BOT_NAME} | Админ-панель</b>\n\n{E.get('👇')} <b>Выберите раздел:</b>"
    
    if isinstance(event, Message):
        await event.answer(text, reply_markup=get_admin_keyboard(), parse_mode="HTML")
    else:
        await event.message.edit_text(text, reply_markup=get_admin_keyboard(), parse_mode="HTML")
        await event.answer()

@router.callback_query(F.data == "admin_stats")
async def admin_stats(callback: CallbackQuery):
    """Статистика"""
    if not is_admin(callback.from_user.id):
        await callback.answer(f"{E.get('⛔')} Нет доступа", show_alert=True)
        return
    
    await callback.message.edit_text(
        f"{E.get('⏳')} <b>Загрузка статистики...</b>",
        reply_markup=ignore_keyboard,
        parse_mode="HTML"
    )
    
    async with AsyncSessionLocal() as session:
        now = datetime.utcnow()
        day_ago = now - timedelta(days=1)
        week_ago = now - timedelta(days=7)
        month_ago = now - timedelta(days=30)
        
        total_users = await session.scalar(select(func.count(User.id))) or 0
        new_users_day = await session.scalar(
            select(func.count(User.id)).where(User.registered_at >= day_ago)
        ) or 0
        new_users_week = await session.scalar(
            select(func.count(User.id)).where(User.registered_at >= week_ago)
        ) or 0
        new_users_month = await session.scalar(
            select(func.count(User.id)).where(User.registered_at >= month_ago)
        ) or 0
        
        total_deals = await session.scalar(select(func.count(Deal.id))) or 0
        active_deals = await session.scalar(
            select(func.count(Deal.id)).where(
                Deal.status.in_([DealStatus.PENDING, DealStatus.PAID, DealStatus.GOODS_SENT])
            )
        ) or 0
        completed_deals = await session.scalar(
            select(func.count(Deal.id)).where(Deal.status == DealStatus.CONFIRMED)
        ) or 0
        disputed_deals = await session.scalar(
            select(func.count(Deal.id)).where(Deal.status == DealStatus.DISPUTE)
        ) or 0
        
        total_amount = await session.scalar(
            select(func.sum(Deal.amount)).where(Deal.status == DealStatus.CONFIRMED)
        ) or 0
        
        pending_withdrawals = await session.scalar(
            select(func.count(WithdrawRequest.id)).where(WithdrawRequest.status == "pending")
        ) or 0
        
        total_deposits = await session.scalar(
            select(func.sum(Deposit.amount)).where(Deposit.status == DepositStatus.ACTIVE)
        ) or 0
        
        pending_deposits = await session.scalar(
            select(func.count(Deposit.id)).where(Deposit.status == DepositStatus.WITHDRAWAL_PENDING)
        ) or 0
        
        active_payments = await session.scalar(
            select(func.count(PaymentTracker.id)).where(
                PaymentTracker.status.in_(["pending", "processing"])
            )
        ) or 0
    
    text = (
        f"<b>{E.get('📊')} {config.BOT_NAME} | Статистика</b>\n\n"
        f"{E.get('👥')} <b>Пользователи:</b>\n"
        f"• Всего: {total_users}\n"
        f"• За 24ч: +{new_users_day}\n"
        f"• За 7д: +{new_users_week}\n"
        f"• За 30д: +{new_users_month}\n\n"
        f"{E.get('📦')} <b>Сделки:</b>\n"
        f"• Всего: {total_deals}\n"
        f"• Активных: {active_deals}\n"
        f"• Завершено: {completed_deals}\n"
        f"• В спорах: {disputed_deals}\n"
        f"• Общая сумма: {total_amount:,.0f}$\n\n"
        f"{E.get('💰')} <b>Депозиты:</b>\n"
        f"• Активных: {total_deposits:,.0f}$\n"
        f"• Заявок на вывод: {pending_deposits}\n\n"
        f"{E.get('💸')} <b>Выводы:</b>\n"
        f"• Ожидают: {pending_withdrawals}\n\n"
        f"{E.get('🔄')} <b>Платежи:</b>\n"
        f"• В обработке: {active_payments}"
    )
    
    await callback.message.edit_text(text, reply_markup=get_admin_keyboard(), parse_mode="HTML")
    await callback.answer()

@router.callback_query(F.data == "admin_withdrawals")
async def admin_withdrawals(callback: CallbackQuery):
    """Запросы на вывод"""
    if not is_admin(callback.from_user.id):
        await callback.answer(f"{E.get('⛔')} Нет доступа", show_alert=True)
        return
    
    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(WithdrawRequest)
            .options(joinedload(WithdrawRequest.user))
            .where(WithdrawRequest.status == "pending")
            .order_by(desc(WithdrawRequest.created_at))
        )
        withdrawals = result.scalars().all()
        
        text = f"<b>{E.get('💰')} {config.BOT_NAME} | Запросы на вывод</b>\n\n"
        
        if withdrawals:
            for w in withdrawals:
                user = w.user
                text += (
                    f"{E.get('💵')} <b>#{w.id}</b> | {w.amount}$\n"
                    f"{E.get('👤')} @{user.username or 'нет'}\n"
                    f"{E.get('📅')} {format_datetime(w.created_at)}\n"
                    f"<code>/withdraw_accept {w.id}</code> - подтвердить\n"
                    f"<code>/withdraw_reject {w.id} причина</code> - отклонить\n"
                    f"<b>━━━━━━━━━━━━━━━━</b>\n\n"
                )
        else:
            text += f"{E.get('💎')} <i>Нет активных запросов</i>"
    
    await callback.message.edit_text(text, reply_markup=get_admin_keyboard(), parse_mode="HTML")
    await callback.answer()

@router.callback_query(F.data == "admin_deposits")
async def admin_deposits(callback: CallbackQuery):
    """Управление депозитами"""
    if not is_admin(callback.from_user.id):
        await callback.answer(f"{E.get('⛔')} Нет доступа", show_alert=True)
        return
    
    await callback.message.edit_text(
        f"{E.get('⏳')} <b>Загрузка депозитов...</b>",
        reply_markup=ignore_keyboard,
        parse_mode="HTML"
    )
    
    async with AsyncSessionLocal() as session:
        pending_result = await session.execute(
            select(Deposit)
            .options(joinedload(Deposit.user))
            .where(Deposit.status == DepositStatus.WITHDRAWAL_PENDING)
            .order_by(desc(Deposit.withdrawal_requested_at))
        )
        pending_deposits = pending_result.scalars().all()
        
        active_result = await session.execute(
            select(Deposit)
            .options(joinedload(Deposit.user))
            .where(Deposit.status == DepositStatus.ACTIVE)
            .order_by(desc(Deposit.created_at))
            .limit(10)
        )
        active_deposits = active_result.scalars().all()
    
    text = f"<b>{E.get('💳')} {config.BOT_NAME} | Управление депозитами</b>\n\n"
    
    if pending_deposits:
        text += f"{E.get('⏳')} <b>ЗАЯВКИ НА ВЫВОД:</b>\n\n"
        for d in pending_deposits:
            user = d.user
            hours_passed = (datetime.utcnow() - d.withdrawal_requested_at).total_seconds() / 3600
            can_withdraw = hours_passed >= 72
            
            status = f"{E.get('✅')} ГОТОВ" if can_withdraw else f"{E.get('⏳')} {72 - int(hours_passed)}ч"
            
            text += (
                f"<b>#{d.id}</b> | {d.amount}$ (к выплате: {(d.amount * 0.97):.2f}$)\n"
                f"{E.get('👤')} @{user.username or 'нет'}\n"
                f"{E.get('📅')} Запрошен: {format_datetime(d.withdrawal_requested_at)}\n"
                f"{E.get('💳')} Реквизиты: <code>{d.withdrawal_destination}</code>\n"
                f"{E.get('📊')} Статус: {status}\n\n"
            )
    else:
        text += f"{E.get('💎')} <i>Нет заявок на вывод</i>\n\n"
    
    if active_deposits:
        text += f"{E.get('💰')} <b>АКТИВНЫЕ ДЕПОЗИТЫ (10 последних):</b>\n\n"
        for d in active_deposits:
            user = d.user
            text += f"• @{user.username}: {d.amount}$ (внесён {d.created_at.strftime('%d.%m')})\n"
    
    await callback.message.edit_text(text, reply_markup=get_admin_keyboard(), parse_mode="HTML")
    await callback.answer()

@router.callback_query(F.data == "admin_channels")
async def admin_channels(callback: CallbackQuery):
    """Управление каналами"""
    if not is_admin(callback.from_user.id):
        await callback.answer(f"{E.get('⛔')} Нет доступа", show_alert=True)
        return
    
    async with AsyncSessionLocal() as session:
        channels = await session.execute(
            select(RequiredChannel).where(RequiredChannel.is_active == True)
        )
        channels = channels.scalars().all()
    
    text = f"<b>{E.get('📢')} {config.BOT_NAME} | Обязательные каналы</b>\n\n"
    
    if channels:
        for ch in channels:
            text += f"{E.get('📢')} {ch.channel_username}\n"
    else:
        text += f"{E.get('💎')} <i>Нет обязательных каналов</i>\n"
    
    text += f"\n{E.get('➕')} /add_channel @channel - добавить\n"
    text += f"{E.get('➖')} /remove_channel @channel - удалить"
    
    await callback.message.edit_text(text, reply_markup=get_admin_keyboard(), parse_mode="HTML")
    await callback.answer()

@router.callback_query(F.data == "admin_commission")
async def admin_commission(callback: CallbackQuery, state: FSMContext):
    """Изменение комиссии"""
    if not is_admin(callback.from_user.id):
        await callback.answer(f"{E.get('⛔')} Нет доступа", show_alert=True)
        return
    
    async with AsyncSessionLocal() as session:
        settings = await session.execute(
            select(AdminSetting).order_by(AdminSetting.id.desc()).limit(1)
        )
        settings = settings.scalar_one_or_none()
        current = settings.commission_percent if settings else config.COMMISSION_PERCENT
    
    text = (
        f"<b>{E.get('⚙️')} {config.BOT_NAME} | Настройка комиссии</b>\n\n"
        f"{E.get('💰')} <b>Текущая комиссия:</b> {current}%\n\n"
        f"{E.get('✏️')} <b>Введите новый процент (0-100):</b>"
    )
    
    await state.set_state(AdminStates.waiting_for_commission)
    await callback.message.edit_text(text, reply_markup=get_back_to_main_keyboard(), parse_mode="HTML")
    await callback.answer()

@router.message(AdminStates.waiting_for_commission)
async def set_commission(message: Message, state: FSMContext):
    """Установка комиссии"""
    if not is_admin(message.from_user.id):
        return
    
    try:
        commission = float(message.text.strip())
        if commission < 0 or commission > 100:
            await message.answer(
                f"{E.get('⛔')} <b>Процент должен быть от 0 до 100</b>",
                parse_mode="HTML"
            )
            return
    except ValueError:
        await message.answer(
            f"{E.get('⛔')} <b>Введите число</b>",
            parse_mode="HTML"
        )
        return
    
    async with AsyncSessionLocal() as session:
        settings = await session.execute(
            select(AdminSetting).order_by(AdminSetting.id.desc()).limit(1)
        )
        settings = settings.scalar_one_or_none()
        
        if settings:
            settings.commission_percent = commission
            settings.updated_by = message.from_user.id
            settings.updated_at = datetime.utcnow()
        else:
            settings = AdminSetting(
                commission_percent=commission,
                updated_by=message.from_user.id
            )
            session.add(settings)
        
        await session.commit()
        
        from handlers.deals import _commission_cache, _commission_cache_time
        _commission_cache = None
        _commission_cache_time = None
    
    await message.answer(
        f"{E.get('✅')} <b>Комиссия изменена на {commission}%</b>",
        reply_markup=get_admin_keyboard(),
        parse_mode="HTML"
    )
    await state.clear()

@router.callback_query(F.data == "admin_disputes")
async def admin_disputes(callback: CallbackQuery):
    """Список споров"""
    if not is_admin(callback.from_user.id):
        await callback.answer(f"{E.get('⛔')} Нет доступа", show_alert=True)
        return
    
    async with AsyncSessionLocal() as session:
        disputes = await session.execute(
            select(Deal)
            .options(joinedload(Deal.buyer), joinedload(Deal.seller))
            .where(Deal.status == DealStatus.DISPUTE)
            .order_by(desc(Deal.updated_at))
        )
        disputes = disputes.scalars().all()
    
    text = f"<b>{E.get('⚖️')} {config.BOT_NAME} | Споры</b>\n\n"
    
    if disputes:
        for deal in disputes:
            text += (
                f"{E.get('🚩')} <b>Сделка #{deal.deal_id}</b>\n"
                f"{E.get('💰')} Сумма: {deal.amount}$\n"
                f"{E.get('👤')} Покупатель: @{deal.buyer.username or deal.buyer.tg_id}\n"
                f"{E.get('👤')} Продавец: @{deal.seller.username or deal.seller.tg_id}\n"
                f"{E.get('📅')} Обновлено: {format_datetime(deal.updated_at)}\n"
                f"<b>━━━━━━━━━━━━━━━━</b>\n\n"
            )
    else:
        text += f"{E.get('✅')} <i>Нет активных споров</i>"
    
    await callback.message.edit_text(text, reply_markup=get_admin_keyboard(), parse_mode="HTML")
    await callback.answer()

@router.message(Command("add_channel"))
async def add_channel(message: Message):
    """Добавление канала"""
    if not is_admin(message.from_user.id):
        return
    
    args = message.text.split()
    if len(args) < 2:
        await message.answer(
            f"{E.get('⛔')} <b>Использование:</b> /add_channel @channel",
            parse_mode="HTML"
        )
        return
    
    channel_input = args[1].strip()
    channel_username = channel_input
    channel_id = None
    
    if channel_input.startswith('-100') and channel_input[4:].isdigit():
        channel_id = int(channel_input)
        channel_username = f"private_channel_{channel_id}"
    
    try:
        chat = await message.bot.get_chat(channel_id if channel_id else channel_username)
        
        async with AsyncSessionLocal() as session:
            existing = await session.execute(
                select(RequiredChannel).where(
                    (RequiredChannel.channel_username == channel_username) |
                    (RequiredChannel.channel_id == channel_id)
                )
            )
            existing = existing.scalar_one_or_none()
            
            if existing:
                existing.is_active = True
                if channel_id:
                    existing.channel_id = channel_id
                existing.title = chat.title
                await message.answer(f"{E.get('✅')} <b>Канал активирован</b>", parse_mode="HTML")
            else:
                new_channel = RequiredChannel(
                    channel_username=channel_username,
                    channel_id=channel_id,
                    title=chat.title,
                    is_active=True
                )
                session.add(new_channel)
                await message.answer(f"{E.get('✅')} <b>Канал добавлен</b>", parse_mode="HTML")
            
            await session.commit()
            
    except Exception as e:
        await message.answer(
            f"{E.get('⛔')} <b>Не удалось проверить канал</b>\n\n<i>Убедитесь, что бот добавлен в канал</i>",
            parse_mode="HTML"
        )

@router.message(Command("remove_channel"))
async def remove_channel(message: Message):
    """Удаление канала"""
    if not is_admin(message.from_user.id):
        return
    
    args = message.text.split()
    if len(args) != 2:
        await message.answer(
            f"{E.get('⛔')} <b>Использование:</b> /remove_channel @channel",
            parse_mode="HTML"
        )
        return
    
    channel_username = args[1].strip()
    
    async with AsyncSessionLocal() as session:
        channel = await session.execute(
            select(RequiredChannel).where(RequiredChannel.channel_username == channel_username)
        )
        channel = channel.scalar_one_or_none()
        
        if channel:
            channel.is_active = False
            await session.commit()
            await message.answer(f"{E.get('✅')} <b>Канал {channel_username} удален</b>", parse_mode="HTML")
        else:
            await message.answer(f"{E.get('⛔')} <b>Канал не найден</b>", parse_mode="HTML")