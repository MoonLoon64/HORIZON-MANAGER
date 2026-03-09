import asyncio
import sys
from pathlib import Path
from aiogram import Bot, Dispatcher
from aiogram.enums import ParseMode
from aiogram.client.default import DefaultBotProperties
from loguru import logger
import signal

from config import config
from database import init_db
from middlewares import SubscriptionMiddleware, UserActivityMiddleware, RateLimitMiddleware
from handlers import (
    start, deals, profile, reputation, support, admin,
    chat_reputation, payments, withdraw, deposit
)
from services.ssl_manager import ssl_manager
from scheduler.payment_checker import payment_checker
from services.crypto_pay import crypto_pay

# Настройка логирования с UTF-8
logger.add(
    "logs/bot.log",
    rotation="500 MB",
    retention="10 days",
    format="{time:YYYY-MM-DD HH:mm:ss} | {level} | {message}",
    level="INFO",
    encoding="utf-8"  # ВАЖНО!
)
logger.add(
    "logs/errors.log",
    rotation="100 MB",
    retention="30 days",
    format="{time:YYYY-MM-DD HH:mm:ss} | {level} | {message}",
    level="ERROR",
    encoding="utf-8"  # ВАЖНО!
)

bot = None
dp = None
shutdown_event = asyncio.Event()

async def on_shutdown():
    logger.info("Shutting down bot...")
    await payment_checker.stop()
    await ssl_manager.close()
    if bot:
        await bot.session.close()
    logger.info("Bot stopped")

def signal_handler():
    logger.info("Received signal, shutting down...")
    asyncio.create_task(on_shutdown())
    shutdown_event.set()

async def main():
    global bot, dp
    
    logger.info(f"Starting {config.BOT_NAME} bot...")
    
    await init_db()
    logger.info("Database initialized")
    
    bot = Bot(
        token=config.BOT_TOKEN,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML)
    )
    
    dp = Dispatcher()
    
    dp.message.middleware(SubscriptionMiddleware())
    dp.message.middleware(UserActivityMiddleware())
    dp.message.middleware(RateLimitMiddleware(rate_limit=config.RATE_LIMIT))
    
    dp.include_router(chat_reputation.router)
    dp.include_router(start.router)
    dp.include_router(profile.router)
    dp.include_router(reputation.router)
    dp.include_router(withdraw.router)
    dp.include_router(deals.router)
    dp.include_router(payments.router)
    dp.include_router(support.router)
    dp.include_router(admin.router)
    dp.include_router(deposit.router)
    
    if config.WEBHOOK_URL:
        webhook_url = f"{config.WEBHOOK_URL}{config.WEBHOOK_PATH}"
        await bot.set_webhook(
            url=webhook_url,
            drop_pending_updates=True,
            max_connections=40
        )
        logger.info(f"Webhook set to {webhook_url}")
        await crypto_pay.set_webhook(webhook_url)
    else:
        await bot.delete_webhook(drop_pending_updates=True)
        logger.info("Webhook deleted, using polling")
    
    await payment_checker.start()
    
    try:
        if config.WEBHOOK_URL:
            import multiprocessing
            from webhook_server import start_webhook_server
            
            webhook_process = multiprocessing.Process(target=start_webhook_server)
            webhook_process.start()
            
            while True:
                await asyncio.sleep(1)
        else:
            logger.info("Starting polling...")
            await dp.start_polling(bot)
    
    except (KeyboardInterrupt, SystemExit):
        logger.info("Bot stopped by user")
    except Exception as e:
        logger.error(f"Error in main: {e}")
    finally:
        await on_shutdown()

if __name__ == "__main__":
    sys.path.append(str(Path(__file__).parent))
    
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Bot stopped by user")
    except Exception as e:
        logger.error(f"Fatal error: {e}")
        import traceback
        traceback.print_exc()
    finally:
        logger.info("Shutdown complete")