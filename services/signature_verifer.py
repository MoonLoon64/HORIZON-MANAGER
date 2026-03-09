import hmac
import hashlib
import json
from typing import Dict, Any
from loguru import logger

from config import config

class SignatureVerifier:
    """Проверка подписей вебхуков CryptoPay"""
    
    @staticmethod
    def verify_cryptopay_signature(
        request_body: bytes,
        signature_header: str,
        secret_token: str = None
    ) -> bool:
        """
        Проверка подписи от CryptoPay
        
        CryptoPay использует HMAC-SHA256 с токеном бота
        """
        if not secret_token:
            secret_token = config.CRYPTOPAY_TOKEN
        
        try:
            # Создаём подпись
            signature = hmac.new(
                key=secret_token.encode('utf-8'),
                msg=request_body,
                digestmod=hashlib.sha256
            ).hexdigest()
            
            # Сравниваем с заголовком
            expected = f"sha256={signature}"
            return hmac.compare_digest(expected, signature_header)
            
        except Exception as e:
            logger.error(f"Signature verification error: {e}")
            return False
    
    @staticmethod
    def verify_telegram_signature(
        data: Dict[str, Any],
        bot_token: str = None
    ) -> bool:
        """
        Проверка подписи от Telegram (для login widget и т.д.)
        """
        if not bot_token:
            bot_token = config.BOT_TOKEN
        
        # TODO: Реализовать при необходимости
        return True

# Глобальный экземпляр
signature_verifier = SignatureVerifier()