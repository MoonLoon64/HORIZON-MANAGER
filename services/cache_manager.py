from typing import Optional, Any
from datetime import datetime, timedelta
from loguru import logger
import json

class SimpleCache:
    """Простой кэш в памяти (без Redis)"""
    
    def __init__(self, ttl: int = 300):
        self._cache = {}
        self._ttl = ttl
        self._timestamps = {}
    
    async def get(self, key: str) -> Optional[Any]:
        """Получение из кэша"""
        try:
            if key in self._cache and key in self._timestamps:
                # Проверяем, не истёк ли срок
                if datetime.utcnow() < self._timestamps[key]:
                    return self._cache[key]
                else:
                    # Удаляем истёкшее
                    del self._cache[key]
                    del self._timestamps[key]
            return None
        except Exception as e:
            logger.error(f"Cache get error: {e}")
            return None
    
    async def set(self, key: str, value: Any, ttl: int = None):
        """Сохранение в кэш"""
        try:
            ttl = ttl or self._ttl
            self._cache[key] = value
            self._timestamps[key] = datetime.utcnow() + timedelta(seconds=ttl)
        except Exception as e:
            logger.error(f"Cache set error: {e}")
    
    async def delete(self, key: str):
        """Удаление из кэша"""
        try:
            if key in self._cache:
                del self._cache[key]
            if key in self._timestamps:
                del self._timestamps[key]
        except Exception as e:
            logger.error(f"Cache delete error: {e}")
    
    async def clear_pattern(self, pattern: str):
        """Очистка по паттерну"""
        try:
            keys_to_delete = [k for k in self._cache.keys() if pattern in k]
            for key in keys_to_delete:
                await self.delete(key)
        except Exception as e:
            logger.error(f"Cache clear pattern error: {e}")

class CacheManager:
    """Менеджер кэширования"""
    
    def __init__(self):
        # Используем простой кэш в памяти
        self.cache = SimpleCache(ttl=300)
        logger.info("✅ Simple cache initialized (in memory)")
    
    async def get(self, key: str) -> Optional[Any]:
        """Получение из кэша"""
        return await self.cache.get(key)
    
    async def set(self, key: str, value: Any, ttl: int = 300):
        """Сохранение в кэш"""
        await self.cache.set(key, value, ttl)
    
    async def delete(self, key: str):
        """Удаление из кэша"""
        await self.cache.delete(key)
    
    async def clear_pattern(self, pattern: str):
        """Очистка по паттерну"""
        await self.cache.clear_pattern(pattern)

# Глобальный экземпляр
cache = CacheManager()