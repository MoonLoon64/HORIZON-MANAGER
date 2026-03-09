from aiogram import Router, F
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.filters import Command
from sqlalchemy import select
from sqlalchemy.orm import joinedload
from loguru import logger
from datetime import datetime

from database import AsyncSessionLocal
from models import User, UserBalance, WithdrawRequest
from keyboards import get_back_to_main_keyboard, get_balance_keyboard
from config import config
from utils.emoji import E

router = Router()

@router.callback_query(F.data == "request_withdraw")
async def request_withdraw(callback: CallbackQuery):
    """Запрос на вывод средств"""
    user_id = callback.from_user.id
    username = callback.from_user.username or f"user_{user_id}"
    
    async with AsyncSessionLocal() as session:
        balance = await session.execute(
            select(UserBalance).where(UserBalance.user_id == user_id)
        )
        balance = balance.scalar_one_or_none()
        
        if not balance or balance.balance < 5:
            await callback.answer(
                f"{E.get('⛔')} Недостаточно средств (мин. 5$)",
                show_alert=True
            )
            return
        
        existing = await session.execute(
            select(WithdrawRequest).where(
                WithdrawRequest.user_id == user_id,
                WithdrawRequest.status == "pending"
            )
        )
        if existing.scalar_one_or_none():
            await callback.answer(
                f"{E.get('⛔')} У вас уже есть активный запрос",
                show_alert=True
            )
            return
        
        amount = balance.balance
        withdraw_request = WithdrawRequest(
            user_id=user_id,
            amount=amount,
            status="pending"
        )
        session.add(withdraw_request)
        
        balance.balance = 0
        
        await session.commit()
        await session.refresh(withdraw_request)
        
        # Уведомляем админов
        for admin_id in config.ADMIN_IDS:
            try:
                keyboard = InlineKeyboardMarkup(inline_keyboard=[
                    [
                        InlineKeyboardButton(
                            text=f"{E.get('✅')} Подтвердить",
                            callback_data=f"admin_withdraw_accept_{withdraw_request.id}"
                        ),
                        InlineKeyboardButton(
                            text=f"{E.get('❌')} Отклонить",
                            callback_data=f"admin_withdraw_reject_{withdraw_request.id}"
                        )
                    ]
                ])
                
                await callback.bot.send_message(
                    admin_id,
                    f"<b>{E.get('💰')} НОВЫЙ ЗАПРОС НА ВЫВОД</b>\n\n"
                    f"{E.get('👤')} <b>От:</b> @{username}\n"
                    f"<b>ID:</b> <code>{user_id}</code>\n"
                    f"{E.get('💵')} <b>Сумма:</b> {amount}$\n"
                    f"{E.get('🆔')} <b>ID запроса:</b> #{withdraw_request.id}",
                    reply_markup=keyboard,
                    parse_mode="HTML"
                )
            except Exception as e:
                logger.error(f"Failed to notify admin {admin_id}: {e}")
    
    await callback.message.edit_text(
        f"<b>{E.get('✅')} {config.BOT_NAME}</b>\n\n"
        f"{E.get('💰')} <b>Запрос на вывод {amount}$ отправлен!</b>\n\n"
        f"{E.get('⏳')} <i>Ожидайте обработки администратором</i>",
        reply_markup=get_balance_keyboard(False),
        parse_mode="HTML"
    )
    await callback.answer()

@router.message(Command("withdraw_accept"))
async def accept_withdraw(message: Message):
    """Подтверждение вывода (админ-команда)"""
    if message.from_user.id not in config.ADMIN_IDS:
        return
    
    args = message.text.split()
    if len(args) != 2:
        await message.answer(
            f"{E.get('⛔')} <b>Использование:</b> /withdraw_accept <id>",
            parse_mode="HTML"
        )
        return
    
    try:
        request_id = int(args[1])
    except ValueError:
        await message.answer(
            f"{E.get('⛔')} <b>Неверный ID</b>",
            parse_mode="HTML"
        )
        return
    
    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(WithdrawRequest)
            .options(joinedload(WithdrawRequest.user))
            .where(WithdrawRequest.id == request_id)
        )
        request = result.scalar_one_or_none()
        
        if not request or request.status != "pending":
            await message.answer(
                f"{E.get('⛔')} <b>Запрос не найден или уже обработан</b>",
                parse_mode="HTML"
            )
            return
        
        request.status = "completed"
        request.completed_at = datetime.utcnow()
        request.admin_id = message.from_user.id
        
        balance = await session.execute(
            select(UserBalance).where(UserBalance.user_id == request.user_id)
        )
        balance = balance.scalar_one()
        balance.total_withdrawn += request.amount
        
        await session.commit()
        
        try:
            keyboard = InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(
                    text=f"{E.get('📞')} Поддержка",
                    url=f"https://t.me/{config.SUPPORT_USERNAME}"
                )]
            ])
            
            await message.bot.send_message(
                request.user_id,
                f"<b>{E.get('✅')} {config.BOT_NAME}</b>\n\n"
                f"{E.get('💰')} <b>Вывод {request.amount}$ подтверждён!</b>\n\n"
                f"{E.get('💎')} Администратор перевёл средства вручную",
                reply_markup=keyboard,
                parse_mode="HTML"
            )
        except Exception as e:
            logger.error(f"Failed to notify user about withdrawal: {e}")
        
        await message.answer(
            f"{E.get('✅')} <b>Вывод #{request_id} подтверждён</b>\n\n"
            f"{E.get('💰')} Сумма: {request.amount}$\n"
            f"{E.get('👤')} Пользователь: @{request.user.username}\n\n"
            f"<i>Не забудьте перевести средства вручную!</i>",
            parse_mode="HTML"
        )

@router.message(Command("withdraw_reject"))
async def reject_withdraw(message: Message):
    """Отклонение вывода (админ-команда)"""
    if message.from_user.id not in config.ADMIN_IDS:
        return
    
    args = message.text.split()
    if len(args) < 2:
        await message.answer(
            f"{E.get('⛔')} <b>Использование:</b> /withdraw_reject <id> [причина]",
            parse_mode="HTML"
        )
        return
    
    try:
        request_id = int(args[1])
        reason = ' '.join(args[2:]) if len(args) > 2 else "Причина не указана"
    except ValueError:
        await message.answer(
            f"{E.get('⛔')} <b>Неверный ID</b>",
            parse_mode="HTML"
        )
        return
    
    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(WithdrawRequest)
            .options(joinedload(WithdrawRequest.user))
            .where(WithdrawRequest.id == request_id)
        )
        request = result.scalar_one_or_none()
        
        if not request or request.status != "pending":
            await message.answer(
                f"{E.get('⛔')} <b>Запрос не найден или уже обработан</b>",
                parse_mode="HTML"
            )
            return
        
        balance = await session.execute(
            select(UserBalance).where(UserBalance.user_id == request.user_id)
        )
        balance = balance.scalar_one()
        balance.balance += request.amount
        
        request.status = "rejected"
        request.completed_at = datetime.utcnow()
        request.admin_id = message.from_user.id
        
        await session.commit()
        
        try:
            await message.bot.send_message(
                request.user_id,
                f"<b>{E.get('⛔')} {config.BOT_NAME}</b>\n\n"
                f"{E.get('💰')} <b>Вывод {request.amount}$ отклонён</b>\n\n"
                f"{E.get('📝')} <b>Причина:</b> {reason}\n\n"
                f"{E.get('🔄')} <i>Средства возвращены на баланс</i>",
                parse_mode="HTML"
            )
        except Exception as e:
            logger.error(f"Failed to notify user about rejection: {e}")
        
        await message.answer(
            f"{E.get('✅')} <b>Запрос #{request_id} отклонён</b>\n\n"
            f"{E.get('👤')} Пользователь: @{request.user.username}\n"
            f"{E.get('💰')} Сумма: {request.amount}$",
            parse_mode="HTML"
        )

@router.callback_query(F.data.startswith("admin_withdraw_accept_"))
async def admin_withdraw_accept(callback: CallbackQuery):
    """Подтверждение вывода через инлайн-кнопку"""
    if callback.from_user.id not in config.ADMIN_IDS:
        await callback.answer(f"{E.get('⛔')} Нет доступа", show_alert=True)
        return
    
    request_id = int(callback.data.replace("admin_withdraw_accept_", ""))
    
    async with AsyncSessionLocal() as session:
        request = await session.execute(
            select(WithdrawRequest)
            .options(joinedload(WithdrawRequest.user))
            .where(WithdrawRequest.id == request_id)
        )
        request = request.scalar_one_or_none()
        
        if not request or request.status != "pending":
            await callback.answer(
                f"{E.get('⛔')} Запрос не найден",
                show_alert=True
            )
            return
        
        request.status = "completed"
        request.completed_at = datetime.utcnow()
        request.admin_id = callback.from_user.id
        
        balance = await session.execute(
            select(UserBalance).where(UserBalance.user_id == request.user_id)
        )
        balance = balance.scalar_one()
        balance.total_withdrawn += request.amount
        
        await session.commit()
        
        try:
            await callback.bot.send_message(
                request.user_id,
                f"<b>{E.get('✅')} {config.BOT_NAME}</b>\n\n"
                f"{E.get('💰')} <b>Вывод {request.amount}$ подтверждён!</b>",
                parse_mode="HTML"
            )
        except:
            pass
    
    await callback.message.edit_text(
        f"{E.get('✅')} <b>Вывод #{request_id} подтверждён</b>\n\n"
        f"{E.get('💰')} Сумма: {request.amount}$\n"
        f"{E.get('👤')} Пользователь: @{request.user.username}",
        parse_mode="HTML"
    )
    await callback.answer()

@router.callback_query(F.data.startswith("admin_withdraw_reject_"))
async def admin_withdraw_reject(callback: CallbackQuery):
    """Отклонение вывода через инлайн-кнопку"""
    if callback.from_user.id not in config.ADMIN_IDS:
        await callback.answer(f"{E.get('⛔')} Нет доступа", show_alert=True)
        return
    
    request_id = int(callback.data.replace("admin_withdraw_reject_", ""))
    
    async with AsyncSessionLocal() as session:
        request = await session.execute(
            select(WithdrawRequest)
            .options(joinedload(WithdrawRequest.user))
            .where(WithdrawRequest.id == request_id)
        )
        request = request.scalar_one_or_none()
        
        if not request or request.status != "pending":
            await callback.answer(
                f"{E.get('⛔')} Запрос не найден",
                show_alert=True
            )
            return
        
        balance = await session.execute(
            select(UserBalance).where(UserBalance.user_id == request.user_id)
        )
        balance = balance.scalar_one()
        balance.balance += request.amount
        
        request.status = "rejected"
        request.completed_at = datetime.utcnow()
        request.admin_id = callback.from_user.id
        
        await session.commit()
        
        try:
            await callback.bot.send_message(
                request.user_id,
                f"<b>{E.get('⛔')} {config.BOT_NAME}</b>\n\n"
                f"{E.get('💰')} <b>Вывод {request.amount}$ отклонён</b>",
                parse_mode="HTML"
            )
        except:
            pass
    
    await callback.message.edit_text(
        f"{E.get('✅')} <b>Запрос #{request_id} отклонён</b>\n\n"
        f"{E.get('👤')} Пользователь: @{request.user.username}\n"
        f"{E.get('💰')} Сумма: {request.amount}$",
        parse_mode="HTML"
    )
    await callback.answer()