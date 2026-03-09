from typing import Callable, Dict, Any, Awaitable
from aiogram import BaseMiddleware
from aiogram.types import TelegramObject, Message, CallbackQuery
from sqlalchemy import select
from loguru import logger
from datetime import datetime
import asyncio
from cachetools import TTLCache

from models import User, RequiredChannel
from database import AsyncSessionLocal
from config import config
from keyboards import get_subscription_keyboard
from utils.emoji import emoji_text
from services.ssl_manager import ssl_manager
from services.cache_manager import cache

# Кэш для проверки подписок (5 минут)
_subscription_cache = TTLCache(maxsize=1000, ttl=300)

class SubscriptionMiddleware(BaseMiddleware):
    """
    Middleware для проверки подписки на обязательные каналы
    """
    
    async def __call__(
        self,
        handler: Callable[[TelegramObject, Dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: Dict[str, Any]
    ) -> Any:
        
        # Пропускаем callback'и
        if isinstance(event, CallbackQuery):
            return await handler(event, data)
        
        if isinstance(event, Message):
            # Проверяем тип чата
            if event.chat.type != "private":
                return await handler(event, data)
            
            user_id = event.from_user.id
            
            # Админы всегда проходят
            if user_id in config.ADMIN_IDS:
                return await handler(event, data)
            
            # Команда /start всегда доступна
            if event.text and event.text == "/start":
                return await handler(event, data)
            
            # Проверяем кэш
            cache_key = f"subscription:{user_id}"
            cached_result = await cache.get(cache_key)
            
            if cached_result is not None:
                if cached_result["subscribed"]:
                    return await handler(event, data)
                else:
                    # Отправляем сообщение о необходимости подписки
                    await self._send_subscription_required(event, cached_result["channels"])
                    return
            
            # Получаем список обязательных каналов
            async with AsyncSessionLocal() as session:
                result = await session.execute(
                    select(RequiredChannel).where(RequiredChannel.is_active == True)
                )
                channels = result.scalars().all()
                
                if not channels:
                    return await handler(event, data)
            
            # Проверяем подписку на каждый канал
            not_subscribed = []
            session = await ssl_manager.get_session()
            
            try:
                for channel in channels:
                    chat_id = channel.channel_id or channel.channel_username
                    if isinstance(chat_id, str) and not chat_id.startswith('@'):
                        chat_id = f"@{chat_id}"
                    
                    display_name = channel.title or chat_id
                    
                    # Проверяем через API Telegram
                    url = f"https://api.telegram.org/bot{config.BOT_TOKEN}/getChatMember"
                    params = {"chat_id": chat_id, "user_id": user_id}
                    
                    try:
                        async with session.get(url, params=params, timeout=10) as response:
                            if response.status == 200:
                                data = await response.json()
                                if data.get("ok"):
                                    status = data["result"]["status"]
                                    if status not in ["member", "administrator", "creator"]:
                                        not_subscribed.append(display_name)
                                else:
                                    not_subscribed.append(display_name)
                            else:
                                not_subscribed.append(display_name)
                    except asyncio.TimeoutError:
                        logger.error(f"Timeout checking {chat_id}")
                        not_subscribed.append(display_name)
                    except Exception as e:
                        logger.error(f"Error checking {chat_id}: {e}")
                        not_subscribed.append(display_name)
            finally:
                await session.close()
            
            # Сохраняем в кэш
            is_subscribed = len(not_subscribed) == 0
            await cache.set(
                cache_key,
                {"subscribed": is_subscribed, "channels": not_subscribed},
                ttl=300
            )
            
            if not_subscribed:
                await self._send_subscription_required(event, not_subscribed)
                return
        
        return await handler(event, data)
    
    async def _send_subscription_required(self, event: Message, channels: list):
        """Отправка сообщения о необходимости подписки"""
        text = (
            f"<b># {config.BOT_NAME}</b>\n\n"
            f"{emoji_text('⛔')} <b>Для использования бота необходимо подписаться на каналы:</b>\n\n"
        )
        
        for channel in channels:
            text += f"• {channel}\n"
        
        text += f"\n{emoji_text('✅')} <b>После подписки нажмите кнопку</b>"
        
        await event.answer(
            text,
            reply_markup=get_subscription_keyboard(),
            parse_mode="HTML"
        )

class UserActivityMiddleware(BaseMiddleware):
    """
    Middleware для отслеживания активности пользователей
    """
    
    async def __call__(
        self,
        handler: Callable[[TelegramObject, Dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: Dict[str, Any]
    ) -> Any:
        
        if isinstance(event, Message):
            user_id = event.from_user.id
            username = event.from_user.username
            full_name = event.from_user.full_name
            
            # Получаем bio пользователя
            about = None
            try:
                chat = await event.bot.get_chat(user_id)
                about = chat.bio if hasattr(chat, 'bio') else None
            except:
                pass
            
            # Обновляем в БД асинхронно (не блокируем обработку)
            asyncio.create_task(
                self._update_user(user_id, username, full_name, about)
            )
        
        return await handler(event, data)
    
    async def _update_user(self, user_id: int, username: str, full_name: str, about: str):
        """Обновление информации о пользователе"""
        try:
            async with AsyncSessionLocal() as session:
                result = await session.execute(
                    select(User).where(User.tg_id == user_id)
                )
                user = result.scalar_one_or_none()
                
                if not user:
                    user = User(
                        tg_id=user_id,
                        username=username,
                        full_name=full_name,
                        about=about
                    )
                    session.add(user)
                    logger.info(f"New user registered: {user_id} (@{username})")
                else:
                    user.username = username
                    user.full_name = full_name
                    if about:
                        user.about = about
                    user.last_activity = datetime.utcnow()
                
                await session.commit()
        except Exception as e:
            logger.error(f"Error updating user {user_id}: {e}")

class RateLimitMiddleware(BaseMiddleware):
    """
    Middleware для ограничения частоты запросов
    """
    
    def __init__(self, rate_limit: int = 1):
        self.rate_limit = rate_limit  # сообщений в секунду
        self.user_timestamps = {}
    
    async def __call__(
        self,
        handler: Callable[[TelegramObject, Dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: Dict[str, Any]
    ) -> Any:
        
        if isinstance(event, Message):
            user_id = event.from_user.id
            
            # Админы без ограничений
            if user_id in config.ADMIN_IDS:
                return await handler(event, data)
            
            now = datetime.utcnow().timestamp()
            
            if user_id in self.user_timestamps:
                last_time = self.user_timestamps[user_id]
                if now - last_time < 1.0 / self.rate_limit:
                    # Слишком часто
                    await event.answer(
                        f"{emoji_text('⏳')} <b>Слишком много запросов. Пожалуйста, подождите.</b>",
                        parse_mode="HTML"
                    )
                    return
            
            self.user_timestamps[user_id] = now
        
        return await handler(event, data)