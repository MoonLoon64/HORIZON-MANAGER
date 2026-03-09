from aiogram import Router, F
from aiogram.types import Message, CallbackQuery
from sqlalchemy import select, func
from sqlalchemy.orm import joinedload
from datetime import datetime, timedelta

from database import AsyncSessionLocal
from models import User, Deal, Reputation, UserBalance, DealStatus
from keyboards import get_profile_keyboard, get_balance_keyboard, get_back_to_main_keyboard
from config import config
from utils.helpers import format_datetime
from utils.emoji import E

router = Router()

@router.callback_query(F.data == "my_profile")
async def show_my_profile(callback: CallbackQuery):
    """Показ профиля пользователя"""
    user_id = callback.from_user.id
    
    async with AsyncSessionLocal() as session:
        # Получаем пользователя с балансом
        result = await session.execute(
            select(User)
            .options(joinedload(User.balance))
            .where(User.tg_id == user_id)
        )
        user = result.scalar_one()
        
        # Статистика сделок
        buyer_count = await session.scalar(
            select(func.count(Deal.id)).where(Deal.buyer_id == user_id)
        ) or 0
        
        seller_count = await session.scalar(
            select(func.count(Deal.id)).where(Deal.seller_id == user_id)
        ) or 0
        
        # Активные сделки
        active_count = await session.scalar(
            select(func.count(Deal.id)).where(
                Deal.status.in_([
                    DealStatus.PENDING,
                    DealStatus.PAID,
                    DealStatus.GOODS_SENT
                ]),
                (Deal.buyer_id == user_id) | (Deal.seller_id == user_id)
            )
        ) or 0
        
        # Репутация
        pos_count = await session.scalar(
            select(func.count(Reputation.id)).where(
                Reputation.to_user_id == user_id,
                Reputation.type == "positive"
            )
        ) or 0
        
        neg_count = await session.scalar(
            select(func.count(Reputation.id)).where(
                Reputation.to_user_id == user_id,
                Reputation.type == "negative"
            )
        ) or 0
        
        # Сделки за последние 30 дней
        month_ago = datetime.utcnow() - timedelta(days=30)
        month_deals = await session.scalar(
            select(func.count(Deal.id)).where(
                (Deal.buyer_id == user_id) | (Deal.seller_id == user_id),
                Deal.created_at >= month_ago
            )
        ) or 0
        
        balance = user.balance.balance if user.balance else 0
        total_earned = user.balance.total_earned if user.balance else 0
        total_withdrawn = user.balance.total_withdrawn if user.balance else 0
    
    # Определяем статус пользователя
    total_deals = buyer_count + seller_count
    if total_deals == 0:
        status = f"{E.get('🆕')} Новичок"
    elif total_deals < 10:
        status = f"{E.get('🌱')} Начинающий"
    elif total_deals < 50:
        status = f"{E.get('⭐')} Опытный"
    elif total_deals < 100:
        status = f"{E.get('💎')} Продвинутый"
    else:
        status = f"{E.get('👑')} Профессионал"
    
    text = (
        f"<b>{E.get('👤')} {config.BOT_NAME} | Профиль</b>\n\n"
        f"{E.get('📌')} <b>Информация:</b>\n"
        f"• ID: <code>{user_id}</code>\n"
        f"• Username: @{user.username or 'нет'}\n"
        f"• Статус: {status}\n"
        f"• Регистрация: {format_datetime(user.registered_at)}\n\n"
        f"<b>━━━━━━━━━━━━━━━━</b>\n\n"
        f"{E.get('📊')} <b>Статистика сделок:</b>\n"
        f"• Всего: {total_deals}\n"
        f"  ├ {E.get('💰')} Как покупатель: {buyer_count}\n"
        f"  └ {E.get('📦')} Как продавец: {seller_count}\n"
        f"• {E.get('🔄')} За 30 дней: {month_deals}\n"
        f"• {E.get('⏳')} Активных: {active_count}\n\n"
        f"{E.get('⭐')} <b>Репутация:</b>\n"
        f"  {E.get('👍')} Положительных: {pos_count}\n"
        f"  {E.get('👎')} Отрицательных: {neg_count}\n"
        f"  {E.get('📊')} Рейтинг: {pos_count - neg_count}\n\n"
        f"{E.get('💰')} <b>Финансы:</b>\n"
        f"  • Доступно: {balance:.2f}$\n"
        f"  • Заработано: {total_earned:.2f}$\n"
        f"  • Выведено: {total_withdrawn:.2f}$"
    )
    
    await callback.message.edit_text(
        text,
        reply_markup=get_profile_keyboard(),
        parse_mode="HTML"
    )
    await callback.answer()

@router.callback_query(F.data == "my_balance")
async def show_balance(callback: CallbackQuery):
    """Показ баланса пользователя"""
    user_id = callback.from_user.id
    
    async with AsyncSessionLocal() as session:
        # Получаем или создаём баланс
        result = await session.execute(
            select(UserBalance).where(UserBalance.user_id == user_id)
        )
        balance = result.scalar_one_or_none()
        
        if not balance:
            balance = UserBalance(
                user_id=user_id,
                balance=0,
                total_earned=0,
                total_withdrawn=0
            )
            session.add(balance)
            await session.commit()
            await session.refresh(balance)
        
        # Проверяем активные запросы на вывод
        from models import WithdrawRequest
        pending = await session.execute(
            select(WithdrawRequest).where(
                WithdrawRequest.user_id == user_id,
                WithdrawRequest.status == "pending"
            )
        )
        pending_requests = pending.scalars().all()
    
    text = (
        f"<b>{E.get('💰')} {config.BOT_NAME} | Баланс</b>\n\n"
        f"{E.get('💎')} <b>Доступно:</b> {balance.balance:.2f}$\n"
        f"{E.get('📈')} <b>Заработано всего:</b> {balance.total_earned:.2f}$\n"
        f"{E.get('📉')} <b>Выведено всего:</b> {balance.total_withdrawn:.2f}$\n\n"
    )
    
    if pending_requests:
        text += f"{E.get('⏳')} <b>Активные запросы на вывод:</b>\n"
        for req in pending_requests:
            text += f"• {req.amount}$ от {req.created_at.strftime('%d.%m.%Y %H:%M')}\n"
        text += "\n"
    
    has_balance = balance.balance >= 5
    
    await callback.message.edit_text(
        text,
        reply_markup=get_balance_keyboard(has_balance),
        parse_mode="HTML"
    )
    await callback.answer()

@router.callback_query(F.data == "my_reputation")
async def my_reputation(callback: CallbackQuery):
    """Просмотр своей репутации"""
    user_id = callback.from_user.id
    await show_reputation(callback, user_id=user_id)

async def show_reputation(callback_or_message, user_id: int = None, username: str = None):
    """Показ репутации пользователя"""
    from handlers.reputation import show_reputation as show_rep
    await show_rep(callback_or_message, user_id=user_id, username=username)