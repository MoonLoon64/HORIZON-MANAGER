import ssl
import certifi
import aiohttp
from typing import Optional
from loguru import logger

class SSLManager:
    """Единый менеджер SSL-соединений"""
    
    _instance = None
    _ssl_context = None
    _connector = None
    _session = None
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance
    
    def __init__(self):
        pass
    
    def _ensure_initialized(self):
        """Ленивая инициализация"""
        if self._ssl_context is None:
            self._init_ssl()
    
    def _init_ssl(self):
        """Инициализация SSL контекста"""
        try:
            self._ssl_context = ssl.create_default_context(cafile=certifi.where())
            self._connector = aiohttp.TCPConnector(
                ssl=self._ssl_context,
                limit=100,
                limit_per_host=10,
                ttl_dns_cache=300,
                force_close=True
            )
            logger.info("✅ SSL Manager initialized")
        except Exception as e:
            logger.error(f"❌ SSL init error: {e}")
            self._connector = None
    
    async def get_session(self) -> aiohttp.ClientSession:
        """Получение HTTP-сессии"""
        self._ensure_initialized()
        
        if self._session is None or self._session.closed:
            if self._connector:
                self._session = aiohttp.ClientSession(connector=self._connector)
            else:
                self._session = aiohttp.ClientSession()
        return self._session
    
    async def close(self):
        """Закрытие сессии"""
        if self._session and not self._session.closed:
            await self._session.close()
            self._session = None
            logger.info("SSL session closed")
        
        if self._connector and not self._connector.closed:
            await self._connector.close()
            self._connector = None
            logger.info("Connector closed")

# Глобальный экземпляр
ssl_manager = SSLManager()