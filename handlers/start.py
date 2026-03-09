from aiogram import Router, F
from aiogram.types import Message, CallbackQuery
from aiogram.filters import Command, CommandObject
from sqlalchemy import select
from loguru import logger

from database import AsyncSessionLocal
from models import User, AdminSetting
from keyboards import (
    get_main_keyboard, get_back_to_main_keyboard, ignore_keyboard,
    get_rep_link_keyboard
)
from config import config
from utils.emoji import E
from handlers.reputation import show_reputation

router = Router()

@router.message(Command("start"))
async def cmd_start(message: Message, command: CommandObject = None):
    """Обработчик команды /start"""
    user_id = message.from_user.id
    
    # Регистрируем пользователя
    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(User).where(User.tg_id == user_id)
        )
        user = result.scalar_one_or_none()
        
        if not user:
            user = User(
                tg_id=user_id,
                username=message.from_user.username,
                full_name=message.from_user.full_name
            )
            session.add(user)
            await session.commit()
            logger.info(f"Новый пользователь: {user_id} (@{message.from_user.username})")
    
    # Проверяем deep link (например, /start rep_123456)
    if command and command.args:
        args = command.args.split('_')
        
        if len(args) == 2 and args[0] == 'rep':
            target_user_id = int(args[1])
            await show_reputation(message, user_id=target_user_id)
            return
    
    # Получаем комиссию
    async with AsyncSessionLocal() as session:
        settings = await session.execute(
            select(AdminSetting).order_by(AdminSetting.id.desc()).limit(1)
        )
        settings = settings.scalar_one_or_none()
        commission = settings.commission_percent if settings else config.COMMISSION_PERCENT
    
    # Приветственное сообщение
    welcome_text = (
        f"<b>{E.get('🏠')} {config.BOT_NAME}</b>\n\n"
        f"{E.get('👋')} <b>Добро пожаловать!</b>\n\n"
        f"{E.get('💰')} <b>Текущая комиссия:</b> {commission}%\n"
        f"{E.get('🆔')} <b>Ваш ID:</b> <code>{user_id}</code>\n\n"
        f"{E.get('👇')} <b>Выберите действие в меню ниже:</b>"
    )
    
    await message.answer(
        welcome_text,
        reply_markup=get_main_keyboard(),
        parse_mode="HTML"
    )

@router.callback_query(F.data == "main_menu")
async def back_to_main(callback: CallbackQuery):
    """Возврат в главное меню"""
    await callback.message.delete()
    await cmd_start(callback.message)
    await callback.answer()

@router.callback_query(F.data == "check_subscription")
async def check_subscription(callback: CallbackQuery):
    """Проверка подписки после подписки на каналы"""
    await callback.answer(f"{E.get('✅1')} Подписка проверена!")
    await callback.message.delete()
    await cmd_start(callback.message)

@router.callback_query(F.data == "additional")
async def additional_info(callback: CallbackQuery):
    """Дополнительная информация"""
    text = (
        f"<b>{E.get('🆕')} {config.BOT_NAME} | Дополнительно</b>\n\n"
        f"{E.get('💎')} <b>О боте:</b>\n"
        f"GSK GARANT - безопасный гарант-бот для сделок в Telegram\n\n"
        f"{E.get('⚡')} <b>Как это работает:</b>\n"
        f"1️⃣ Создайте сделку\n"
        f"2️⃣ Укажите данные второй стороны\n"
        f"3️⃣ Покупатель оплачивает через CryptoBot\n"
        f"4️⃣ Продавец отправляет товар\n"
        f"5️⃣ Покупатель подтверждает получение\n"
        f"6️⃣ Средства поступают продавцу\n\n"
        f"{E.get('💰')} <b>Комиссия:</b> {config.COMMISSION_PERCENT}%\n"
        f"{E.get('📞')} <b>Поддержка:</b> @{config.SUPPORT_USERNAME}\n\n"
        f"<a href='{config.ADDITIONAL_INFO}'>Подробнее о проекте</a>"
    )
    
    keyboard = get_back_to_main_keyboard()
    
    await callback.message.edit_text(
        text,
        reply_markup=keyboard,
        parse_mode="HTML",
        disable_web_page_preview=True
    )
    await callback.answer()

@router.callback_query(F.data == "support")
async def support_start(callback: CallbackQuery):
    """Меню поддержки"""
    async with AsyncSessionLocal() as session:
        settings = await session.execute(
            select(AdminSetting).order_by(AdminSetting.id.desc()).limit(1)
        )
        settings = settings.scalar_one_or_none()
        support_username = settings.support_username if settings else config.SUPPORT_USERNAME
    
    from keyboards import get_support_keyboard
    
    text = (
        f"<b>{E.get('📞')} {config.BOT_NAME} | Поддержка</b>\n\n"
        f"{E.get('👨‍💼')} <b>Контакт саппорта:</b>\n"
        f"@{support_username}\n\n"
        f"<b>━━━━━━━━━━━━━━━━</b>\n\n"
        f"{E.get('⏰')} <b>Время ответа:</b> обычно в течение часа\n"
        f"{E.get('📌')} <i>Прежде чем писать, проверьте раздел FAQ</i>"
    )
    
    await callback.message.edit_text(
        text,
        reply_markup=get_support_keyboard(support_username),
        parse_mode="HTML"
    )
    await callback.answer()

@router.callback_query(F.data == "support_faq")
async def support_faq(callback: CallbackQuery):
    """Часто задаваемые вопросы"""
    text = (
        f"<b>{E.get('❓')} {config.BOT_NAME} | FAQ</b>\n\n"
        f"{E.get('1️⃣')} <b>Как создать сделку?</b>\n"
        f"Нажмите кнопку «{E.get('⚡')} Создать сделку» в главном меню\n\n"
        
        f"{E.get('2️⃣')} <b>Какая комиссия?</b>\n"
        f"Комиссия бота составляет {config.COMMISSION_PERCENT}%\n\n"
        
        f"{E.get('3️⃣')} <b>Как вывести деньги?</b>\n"
        f"Перейдите в «{E.get('💰')} Баланс» и нажмите «Запросить вывод»\n\n"
        
        f"{E.get('4️⃣')} <b>Что такое страховой депозит?</b>\n"
        f"Это публичное подтверждение вашей надёжности\n\n"
        
        f"{E.get('5️⃣')} <b>Как оставить отзыв?</b>\n"
        f"В чате напишите @username +реп (со скриншотом) или -реп\n\n"
        
        f"{E.get('6️⃣')} <b>Что делать при споре?</b>\n"
        f"В сделке нажмите «{E.get('⚖️')} Открыть спор»\n\n"
        
        f"<b>━━━━━━━━━━━━━━━━</b>\n\n"
        f"{E.get('💎')} <i>Остались вопросы? Напишите в поддержку!</i>"
    )
    
    from keyboards import get_back_keyboard
    await callback.message.edit_text(
        text,
        reply_markup=get_back_keyboard("support"),
        parse_mode="HTML"
    )
    await callback.answer()

@router.callback_query(F.data == "ignore")
async def ignore_callback(callback: CallbackQuery):
    """Заглушка для неактивных кнопок"""
    await callback.answer()

@router.message(Command("help"))
async def help_command(message: Message):
    """Справка по командам"""
    text = (
        f"<b>{E.get('❓')} {config.BOT_NAME} | Помощь</b>\n\n"
        f"{E.get('📋')} <b>Основные команды:</b>\n\n"
        f"/start - Запуск бота\n"
        f"/help - Эта справка\n"
        f"/admin - Панель администратора\n\n"
        f"{E.get('💡')} <b>В группах:</b>\n"
        f"@username +реп - оставить положительный отзыв (со скриншотом)\n"
        f"@username -реп - оставить отрицательный отзыв\n"
        f"/и @username - информация о пользователе"
    )
    
    await message.answer(text, parse_mode="HTML")