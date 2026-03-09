import os
from typing import List, Optional
from dotenv import load_dotenv

load_dotenv()

class Config:
    # Токены
    BOT_TOKEN = os.getenv("BOT_TOKEN")
    CRYPTOPAY_TOKEN = os.getenv("CRYPTOPAY_TOKEN")
    
    # База данных
    DATABASE_URL = os.getenv("DATABASE_URL", "sqlite+aiosqlite:///database.db")
    REDIS_URL = os.getenv("REDIS_URL", None)
    
    # Администраторы
    ADMIN_IDS = [int(id_) for id_ in os.getenv("ADMIN_IDS", "").split(",") if id_]
    
    # Настройки бота
    BOT_NAME = os.getenv("BOT_NAME", "GSK GARANT")
    BOT_USERNAME = os.getenv("BOT_USERNAME", "GSKauto_bot")
    SUPPORT_USERNAME = os.getenv("SUPPORT_USERNAME", "Fermer_oz")
    COMMISSION_PERCENT = float(os.getenv("COMMISSION_PERCENT", 3))
    
    # Каналы
    REQUIRED_CHANNELS = [ch.strip() for ch in os.getenv("REQUIRED_CHANNELS", "").split(",") if ch]
    PROJECTS_CHANNEL = os.getenv("PROJECTS_CHANNEL", "@GSKchats")
    ADDITIONAL_INFO = os.getenv("ADDITIONAL_INFO", "https://t.me/GSKchats")
    DEPOSIT_CHANNEL_ID = int(os.getenv("DEPOSIT_CHANNEL_ID", "0"))
    
    # CryptoPay API
    CRYPTO_BOT_API_URL = "https://pay.crypt.bot/api"
    CRYPTO_TESTNET_API_URL = "https://testnet-pay.crypt.bot/api"
    USE_TESTNET = os.getenv("USE_TESTNET", "false").lower() == "true"
    
    @property
    def crypto_api_url(self):
        return self.CRYPTO_TESTNET_API_URL if self.USE_TESTNET else self.CRYPTO_BOT_API_URL
    
    # Вебхуки
    WEBHOOK_URL = os.getenv("WEBHOOK_URL")
    WEBHOOK_PORT = int(os.getenv("WEBHOOK_PORT", "8443"))
    WEBHOOK_PATH = os.getenv("WEBHOOK_PATH", "/webhook")
    
    # Настройки производительности
    CACHE_TTL = 300  # 5 минут
    RATE_LIMIT = 1  # 1 сообщение в секунду

config = Config()