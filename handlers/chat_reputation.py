from aiogram import Router, F
from aiogram.types import Message, CallbackQuery
from sqlalchemy import select, func, and_
from loguru import logger
import re
from datetime import datetime, timedelta

from database import AsyncSessionLocal
from models import User, Reputation, ReputationType, Deposit, DepositStatus
from utils.helpers import parse_reputation_message, format_datetime
from utils.emoji import E
from config import config
from keyboards import get_rep_link_keyboard

router = Router()

# Кэш для защиты от спама (15 минут кулдаун)
_last_reputation = {}

@router.message(F.chat.type.in_({"group", "supergroup"}))
async def handle_group_messages(message: Message):
    """Обработка сообщений в группах"""
    if not message.text and not message.caption:
        return
    
    text = message.text or message.caption
    
    # Команды /i, /info, /и, /инфо
    if text.startswith('/'):
        command = text.split()[0].lower()
        allowed_commands = ['/i', '/info', '/и', '/инфо', '/rep', '/реп']
        
        if command in allowed_commands:
            await show_user_info(message)
        return
    
    # Обработка +реп/-реп
    if re.search(r'[+-]\s*(реп|rep)', text.lower()):
        await handle_reputation_message(message)

async def show_user_info(message: Message):
    """Показывает информацию о пользователе в группе"""
    
    # Определяем целевого пользователя
    target_user_id = None
    target_username = None
    
    args = message.text.split()
    
    if len(args) > 1:
        target = args[1]
        if target.lower() == 'me':
            target_user_id = message.from_user.id
            target_username = message.from_user.username
        else:
            target_username = target.replace('@', '')
    elif message.reply_to_message:
        target_user_id = message.reply_to_message.from_user.id
        target_username = message.reply_to_message.from_user.username
    else:
        target_user_id = message.from_user.id
        target_username = message.from_user.username
    
    async with AsyncSessionLocal() as session:
        # Ищем пользователя
        user = None
        
        if target_user_id:
            result = await session.execute(
                select(User).where(User.tg_id == target_user_id)
            )
            user = result.scalar_one_or_none()
        
        if not user and target_username:
            result = await session.execute(
                select(User).where(func.lower(User.username) == target_username.lower())
            )
            user = result.scalar_one_or_none()
        
        if not user:
            await message.reply(
                f"{E.get('⛔')} <b>Пользователь не найден в базе бота</b>\n\n"
                f"{E.get('💎')} <i>Он должен написать боту: @{config.BOT_USERNAME}</i>",
                parse_mode="HTML"
            )
            return
        
        # Статистика репутации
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
        
        total = pos_count + neg_count
        
        # Определяем статус
        if total <= 5:
            status = f"{E.get('🆕')} Ноунейм"
        elif total <= 20:
            status = f"{E.get('🌱')} Новичок"
        elif total <= 50:
            status = f"{E.get('⭐')} Начинающий"
        elif total <= 100:
            status = f"{E.get('💎')} Продвинутый"
        elif total <= 200:
            status = f"{E.get('👑')} Эксперт"
        else:
            status = f"{E.get('🔥')} Легенда"
        
        # Информация о пользователе
        reg_date = format_datetime(user.registered_at) if user.registered_at else "неизвестно"
        about = user.about if user.about else "не указано"
        
        # Проверяем депозит
        deposit = await session.execute(
            select(Deposit).where(
                Deposit.user_id == user.tg_id,
                Deposit.status == DepositStatus.ACTIVE
            )
        )
        deposit = deposit.scalar_one_or_none()
        deposit_text = f"{E.get('💰')} Депозит: {deposit.amount}$" if deposit else f"{E.get('💰')} Депозит: отсутствует"
        
        rating = pos_count - neg_count
        rating_emoji = E.get('👍') if rating >= 0 else E.get('👎')
        
        text = (
            f"<b>{E.get('⭐')} {config.BOT_NAME} | Информация</b>\n\n"
            f"{E.get('👤')} <b>Пользователь:</b> @{user.username or 'нет username'}\n"
            f"<b>Статус:</b> {status}\n"
            f"<b>ID:</b> <code>{user.tg_id}</code>\n"
            f"<b>Дата регистрации:</b> {reg_date}\n"
            f"<b>О себе:</b> {about}\n"
            f"{deposit_text}\n\n"
            f"<b>━━━━━━━━━━━━━━━━</b>\n\n"
            f"{rating_emoji} <b>Репутация:</b>\n"
            f"  {E.get('👍')} Положительных: {pos_count}\n"
            f"  {E.get('👎')} Отрицательных: {neg_count}\n"
            f"  {E.get('📊')} Рейтинг: {rating}\n\n"
            f"{E.get('⚠️')} <i>Остерегайтесь мошенников!</i>"
        )
        
        await message.reply(
            text,
            reply_markup=get_rep_link_keyboard(user.tg_id),
            parse_mode="HTML",
            disable_web_page_preview=True
        )

async def handle_reputation_message(message: Message):
    """Обработка сообщений с +реп/-реп"""
    
    # Проверяем кулдаун (15 минут)
    user_id = message.from_user.id
    current_time = datetime.utcnow()
    
    if user_id in _last_reputation:
        time_diff = current_time - _last_reputation[user_id]
        if time_diff < timedelta(minutes=15):
            remaining = timedelta(minutes=15) - time_diff
            minutes = remaining.seconds // 60
            seconds = remaining.seconds % 60
            await message.reply(
                f"{E.get('⏳')} <b>Подождите {minutes} мин {seconds} сек</b>",
                parse_mode="HTML"
            )
            return
    
    text = message.text or message.caption
    
    # Парсим сообщение
    result = parse_reputation_message(text)
    if not result:
        return
    
    target_username, rep_type, amount = result
    
    # Проверяем, что не сам себе
    if target_username.lower() == (message.from_user.username or '').lower():
        await message.reply(
            f"{E.get('⛔')} <b>Нельзя оставить отзыв самому себе</b>",
            parse_mode="HTML"
        )
        return
    
    # Для положительного отзыва нужен скриншот
    screenshot_file_id = None
    if message.photo:
        screenshot_file_id = message.photo[-1].file_id
    elif rep_type == '+':
        await message.reply(
            f"{E.get('⛔')} <b>Для положительного отзыва нужен скриншот</b>",
            parse_mode="HTML"
        )
        return
    
    # Ссылка на сообщение
    message_link = f"https://t.me/c/{str(message.chat.id)[4:]}/{message.message_id}"
    
    async with AsyncSessionLocal() as session:
        # Ищем пользователя
        target_result = await session.execute(
            select(User).where(func.lower(User.username) == target_username.lower())
        )
        target_user = target_result.scalar_one_or_none()
        
        if not target_user:
            await message.reply(
                f"{E.get('⛔')} <b>Пользователь @{target_username} не найден</b>\n\n"
                f"{E.get('💎')} <i>Напишите боту: @{config.BOT_USERNAME}</i>",
                parse_mode="HTML"
            )
            return
        
        # Создаём отзыв
        rep = Reputation(
            from_user_id=message.from_user.id,
            to_user_id=target_user.tg_id,
            type=ReputationType.POSITIVE if rep_type == '+' else ReputationType.NEGATIVE,
            amount=amount,
            comment=text,
            screenshot_file_id=screenshot_file_id,
            message_link=message_link,
            chat_id=message.chat.id,
            message_id=message.message_id
        )
        
        session.add(rep)
        await session.commit()
        
        logger.info(
            f"Reputation saved: {rep_type} for @{target_username} "
            f"from @{message.from_user.username}"
        )
    
    # Обновляем время
    _last_reputation[user_id] = current_time
    
    rep_emoji = E.get('👍') if rep_type == '+' else E.get('👎')
    amount_text = f" на {amount}$" if amount else ""
    
    await message.reply(
        f"{rep_emoji} <b>Отзыв для @{target_username}{amount_text} сохранён</b>\n\n"
        f"{E.get('⏳')} <i>Следующий отзыв через 15 минут</i>",
        parse_mode="HTML"
    )