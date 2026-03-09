from aiogram import Router, F
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from sqlalchemy import select

from database import AsyncSessionLocal
from models import AdminSetting
from keyboards import get_back_to_main_keyboard
from config import config
from utils.emoji import emoji_text

router = Router()

@router.message(F.chat.type == "private", F.text == "📞 Поддержка")
async def support_start(message):
    """Меню поддержки"""
    async with AsyncSessionLocal() as session:
        settings = await session.execute(
            select(AdminSetting).order_by(AdminSetting.id.desc()).limit(1)
        )
        settings = settings.scalar_one_or_none()
        support_username = settings.support_username if settings else config.SUPPORT_USERNAME
    
    # Создаём клавиатуру
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(
                text=f"{emoji_text('📞')} Написать в поддержку",
                url=f"https://t.me/{support_username}"
            )
        ],
        [
            InlineKeyboardButton(
                text=f"{emoji_text('❓')} Часто задаваемые вопросы",
                callback_data="support_faq"
            )
        ],
        [
            InlineKeyboardButton(
                text=f"{emoji_text('🏠')} В главное меню",
                callback_data="main_menu"
            )
        ]
    ])
    
    text = (
        f"<b># {config.BOT_NAME} | Поддержка</b>\n\n"
        f"{emoji_text('👨‍💼')} <b>Контакт саппорта:</b>\n"
        f"@{support_username}\n\n"
        f"<b>━━━━━━━━━━━━━━━━</b>\n\n"
        f"{emoji_text('💎')} <b>Время ответа:</b> обычно в течение часа\n"
        f"{emoji_text('⏰')} <b>Режим работы:</b> круглосуточно\n\n"
        f"{emoji_text('📌')} <i>Прежде чем писать, проверьте раздел FAQ</i>"
    )
    
    await message.answer(text, reply_markup=keyboard, parse_mode="HTML")

@router.callback_query(F.data == "support_faq")
async def support_faq(callback):
    """Часто задаваемые вопросы"""
    text = (
        f"<b># {config.BOT_NAME} | FAQ</b>\n\n"
        f"{emoji_text('❓')} <b>Часто задаваемые вопросы:</b>\n\n"
        
        f"{emoji_text('1️⃣')} <b>Как создать сделку?</b>\n"
        f"Нажмите кнопку «⚡ Создать сделку» и следуйте инструкциям.\n\n"
        
        f"{emoji_text('2️⃣')} <b>Какая комиссия?</b>\n"
        f"Комиссия бота составляет {config.COMMISSION_PERCENT}% от суммы сделки.\n\n"
        
        f"{emoji_text('3️⃣')} <b>Как вывести деньги?</b>\n"
        f"Перейдите в «💰 Мой баланс» и нажмите «Запросить вывод».\n\n"
        
        f"{emoji_text('4️⃣')} <b>Что такое страховой депозит?</b>\n"
        f"Это публичное подтверждение вашей надёжности. Депозит виден в канале.\n\n"
        
        f"{emoji_text('5️⃣')} <b>Как оставить отзыв?</b>\n"
        f"В чате напишите +реп @username (со скриншотом) или -реп @username.\n\n"
        
        f"{emoji_text('6️⃣')} <b>Что делать при споре?</b>\n"
        f"В сделке нажмите «💔 Открыть спор» - администратор вмешается.\n\n"
        
        f"<b>━━━━━━━━━━━━━━━━</b>\n\n"
        f"{emoji_text('💎')} <i>Остались вопросы? Напишите в поддержку!</i>"
    )
    
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(
                text=f"{emoji_text('◀️')} Назад",
                callback_data="back_to_support"
            )
        ]
    ])
    
    await callback.message.edit_text(text, reply_markup=keyboard, parse_mode="HTML")
    await callback.answer()

@router.callback_query(F.data == "back_to_support")
async def back_to_support(callback):
    """Возврат в меню поддержки"""
    await support_start(callback.message)
    await callback.answer()