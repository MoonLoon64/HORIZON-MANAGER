import hmac
import hashlib
import asyncio
from typing import Optional, Dict, Any, List
from datetime import datetime
from loguru import logger
import aiohttp

from config import config
from services.ssl_manager import ssl_manager

class CryptoPayService:
    """Сервис для работы с CryptoPay API"""
    
    def __init__(self):
        self.api_url = config.crypto_api_url
        self.token = config.CRYPTOPAY_TOKEN
        self.headers = {
            "Crypto-Pay-API-Token": self.token,
            "Content-Type": "application/json"
        }
    
    async def _request(
        self,
        method: str,
        endpoint: str,
        data: Optional[Dict] = None,
        params: Optional[Dict] = None
    ) -> Optional[Dict[str, Any]]:
        """Базовый метод для запросов к API"""
        url = f"{self.api_url}/{endpoint}"
        
        try:
            session = await ssl_manager.get_session()
            
            async with session.request(
                method=method,
                url=url,
                headers=self.headers,
                json=data,
                params=params,
                timeout=aiohttp.ClientTimeout(total=30)
            ) as response:
                
                if response.status == 200:
                    result = await response.json()
                    if result.get("ok"):
                        return result
                    else:
                        error = result.get("error", {})
                        logger.error(f"CryptoPay API error: {error}")
                        return None
                else:
                    text = await response.text()
                    logger.error(f"CryptoPay HTTP error {response.status}: {text}")
                    return None
                    
        except asyncio.TimeoutError:
            logger.error(f"Request timeout to CryptoPay API: {endpoint}")
            return None
        except Exception as e:
            logger.error(f"CryptoPay request failed: {e}")
            return None
    
    # ==================== INVOICES ====================
    
    async def create_invoice(
        self,
        amount: float,
        description: str = "",
        payload: str = "",
        currency_type: str = "fiat",
        fiat: str = "USD",
        asset: Optional[str] = None,
        expired_in: int = 3600,
        paid_btn_name: str = "viewItem",
        paid_btn_url: str = "https://t.me/GSKauto_bot"
    ) -> Optional[Dict[str, Any]]:
        """Создание счёта (инвойса)"""
        data = {
            "amount": str(amount),
            "description": description,
            "payload": payload,
            "currency_type": currency_type,
            "expired_in": expired_in,
            "paid_btn_name": paid_btn_name,
            "paid_btn_url": paid_btn_url
        }
        
        if currency_type == "fiat":
            data["fiat"] = fiat
        elif asset:
            data["asset"] = asset
        
        result = await self._request("POST", "createInvoice", data=data)
        
        if result and result.get("ok"):
            logger.info(f"Invoice created: {result['result']['invoice_id']} for {amount} {fiat}")
            return result
        return None
    
    async def get_invoices(
        self,
        invoice_ids: Optional[List[int]] = None,
        status: Optional[str] = None,
        offset: int = 0,
        count: int = 100
    ) -> Optional[List[Dict[str, Any]]]:
        """Получение списка счетов"""
        params = {
            "offset": offset,
            "count": min(count, 1000)
        }
        
        if invoice_ids:
            params["invoice_ids"] = ",".join(str(i) for i in invoice_ids)
        
        if status:
            params["status"] = status
        
        result = await self._request("GET", "getInvoices", params=params)
        
        if result and result.get("ok"):
            return result["result"].get("items", [])
        return None
    
    async def get_invoice(self, invoice_id: int) -> Optional[Dict[str, Any]]:
        """Получение конкретного счёта"""
        invoices = await self.get_invoices(invoice_ids=[invoice_id])
        if invoices and len(invoices) > 0:
            return invoices[0]
        return None
    
    async def get_invoice_status(self, invoice_id: int) -> Optional[str]:
        """Получение статуса счёта"""
        invoice = await self.get_invoice(invoice_id)
        if invoice:
            return invoice.get("status")
        return None
    
    # ==================== BALANCE ====================
    
    async def get_balance(self) -> Optional[List[Dict[str, Any]]]:
        """Получение баланса"""
        result = await self._request("GET", "getBalance")
        if result and result.get("ok"):
            return result["result"]
        return None
    
    # ==================== TRANSFERS ====================
    
    async def transfer(
        self,
        user_id: int,
        amount: float,
        asset: str = "USDT",
        spend_id: Optional[str] = None,
        comment: Optional[str] = None
    ) -> Optional[Dict[str, Any]]:
        """Перевод средств"""
        if not spend_id:
            spend_id = f"transfer_{user_id}_{amount}_{int(datetime.utcnow().timestamp())}"
        
        data = {
            "user_id": user_id,
            "asset": asset,
            "amount": str(amount),
            "spend_id": spend_id
        }
        
        if comment:
            data["comment"] = comment
        
        result = await self._request("POST", "transfer", data=data)
        
        if result and result.get("ok"):
            logger.info(f"Transfer completed: {spend_id}")
            return result
        return None
    
    # ==================== CURRENCIES ====================
    
    async def get_currencies(self) -> Optional[List[Dict[str, Any]]]:
        """Получение списка валют"""
        result = await self._request("GET", "getCurrencies")
        if result and result.get("ok"):
            return result["result"]
        return None
    
    # ==================== WEBHOOKS ====================
    
    async def set_webhook(self, url: str) -> bool:
        """Установка вебхука"""
        data = {"url": url}
        result = await self._request("POST", "setWebhook", data=data)
        if result and result.get("ok"):
            logger.info(f"Webhook set to {url}")
            return True
        return False

# Глобальный экземпляр
crypto_pay = CryptoPayService()