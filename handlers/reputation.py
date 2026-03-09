from aiogram import Router, F
from aiogram.types import Message, CallbackQuery
from sqlalchemy import select, func, desc
from sqlalchemy.orm import joinedload
import math

from database import AsyncSessionLocal
from models import User, Reputation, ReputationType
from keyboards import get_reputation_keyboard, get_back_to_main_keyboard, ignore_keyboard
from config import config
from utils.helpers import format_datetime
from utils.emoji import E

router = Router()
ITEMS_PER_PAGE = 5

async def show_reputation(
    callback_or_message,
    username: str = None,
    page: int = 1,
    tab: str = "positive",
    user_id: int = None
):
    """Показывает репутацию пользователя с пагинацией"""
    
    async with AsyncSessionLocal() as session:
        # Находим пользователя
        if user_id:
            result = await session.execute(
                select(User).where(User.tg_id == user_id)
            )
            user = result.scalar_one_or_none()
        elif username:
            clean_username = username.replace('@', '')
            result = await session.execute(
                select(User).where(func.lower(User.username) == clean_username.lower())
            )
            user = result.scalar_one_or_none()
        else:
            user = None
        
        if not user:
            error_text = f"{E.get('⛔')} <b>Пользователь не найден</b>"
            
            if isinstance(callback_or_message, CallbackQuery):
                await callback_or_message.message.edit_text(
                    error_text,
                    reply_markup=get_back_to_main_keyboard(),
                    parse_mode="HTML"
                )
                await callback_or_message.answer()
            else:
                await callback_or_message.answer(
                    error_text,
                    reply_markup=get_back_to_main_keyboard(),
                    parse_mode="HTML"
                )
            return
        
        # Подсчитываем количество
        pos_count = await session.scalar(
            select(func.count(Reputation.id)).where(
                Reputation.to_user_id == user.tg_id,
                Reputation.type == ReputationType.POSITIVE
            )
        ) or 0
        
        neg_count = await session.scalar(
            select(func.count(Reputation.id)).where(
                Reputation.to_user_id == user.tg_id,
                Reputation.type == ReputationType.NEGATIVE
            )
        ) or 0
        
        total_count = pos_count if tab == "positive" else neg_count
        total_pages = math.ceil(total_count / ITEMS_PER_PAGE) if total_count > 0 else 1
        
        # Получаем отзывы для текущей страницы
        offset = (page - 1) * ITEMS_PER_PAGE
        
        query = (
            select(Reputation)
            .options(joinedload(Reputation.from_user))
            .where(Reputation.to_user_id == user.tg_id)
            .order_by(desc(Reputation.created_at))
            .offset(offset)
            .limit(ITEMS_PER_PAGE)
        )
        
        if tab == "positive":
            query = query.where(Reputation.type == ReputationType.POSITIVE)
        else:
            query = query.where(Reputation.type == ReputationType.NEGATIVE)
        
        reputations = (await session.execute(query)).scalars().all()
    
    # Формируем текст
    rating = pos_count - neg_count
    rating_emoji = E.get('👍') if rating >= 0 else E.get('👎')
    
    # Определяем статус
    total = pos_count + neg_count
    if total == 0:
        status = f"{E.get('🆕')} Нет отзывов"
    elif total < 10:
        status = f"{E.get('🌱')} Начинающий"
    elif total < 50:
        status = f"{E.get('⭐')} Опытный"
    elif total < 100:
        status = f"{E.get('💎')} Продвинутый"
    else:
        status = f"{E.get('👑')} Профессионал"
    
    text = (
        f"<b>{E.get('⭐')} {config.BOT_NAME} | Репутация</b>\n\n"
        f"{E.get('👤')} <b>Пользователь:</b> @{user.username}\n"
        f"{E.get('📊')} <b>Статус:</b> {status}\n"
        f"{rating_emoji} <b>Рейтинг:</b> {rating} ({pos_count}/{neg_count})\n\n"
        f"<b>━━━━━━━━━━━━━━━━</b>\n\n"
        f"<b>{E.get('✅') if tab == 'positive' else E.get('❌')} "
        f"{'Положительные' if tab == 'positive' else 'Отрицательные'} отзывы</b>\n"
    )
    
    if total_count > 0:
        start_idx = offset + 1
        end_idx = min(offset + ITEMS_PER_PAGE, total_count)
        text += f"<b>Страница:</b> {start_idx}-{end_idx} из {total_count}\n\n"
        
        for rep in reputations:
            from_user = rep.from_user
            date = format_datetime(rep.created_at)
            
            type_emoji = E.get('👍') if rep.type == "positive" else E.get('👎')
            
            text += f"<b>#{rep.id}</b> • {date}\n"
            text += f"{E.get('👤')} <b>От:</b> @{from_user.username or 'пользователь'}\n"
            
            if rep.amount:
                text += f"{E.get('💰')} <b>Сумма:</b> {rep.amount}$\n"
            
            if rep.comment:
                comment = rep.comment[:100] + "..." if len(rep.comment) > 100 else rep.comment
                text += f"{E.get('📝')} <b>Комментарий:</b> {comment}\n"
            
            if rep.message_link:
                text += f"{E.get('🔗')} <a href='{rep.message_link}'>Ссылка на сообщение</a>\n"
            
            text += "\n<b>━━━━━━━━━━━━━━━━</b>\n\n"
    else:
        text += f"\n{E.get('💎')} <i>Нет отзывов</i>"
    
    keyboard = get_reputation_keyboard(user.tg_id, page, total_pages, tab)
    
    if isinstance(callback_or_message, CallbackQuery):
        await callback_or_message.message.edit_text(
            text,
            reply_markup=keyboard,
            disable_web_page_preview=True,
            parse_mode="HTML"
        )
        await callback_or_message.answer()
    else:
        await callback_or_message.answer(
            text,
            reply_markup=keyboard,
            disable_web_page_preview=True,
            parse_mode="HTML"
        )

@router.callback_query(F.data.startswith("rep_tab_"))
async def reputation_tab(callback: CallbackQuery):
    """Переключение вкладок"""
    parts = callback.data.split("_")
    tab = parts[2]
    user_id = int(parts[3])
    await show_reputation(callback, page=1, tab=tab, user_id=user_id)

@router.callback_query(F.data.startswith("rep_page_"))
async def reputation_page(callback: CallbackQuery):
    """Переключение страниц"""
    parts = callback.data.split("_")
    page = int(parts[2])
    tab = parts[3]
    user_id = int(parts[4])
    await show_reputation(callback, page=page, tab=tab, user_id=user_id)

@router.callback_query(F.data == "ignore")
async def ignore_callback(callback: CallbackQuery):
    """Заглушка"""
    await callback.answer()