from fastapi import FastAPI, Request, HTTPException, Header
from fastapi.responses import JSONResponse
import uvicorn
from loguru import logger
import asyncio
from typing import Optional

from config import config
from services.signature_verifier import signature_verifier
from services.webhook_handler import webhook_handler
from database import AsyncSessionLocal

app = FastAPI(title="GSK GARANT Webhook Server")

@app.get("/health")
async def health_check():
    """Проверка здоровья сервера"""
    return {"status": "ok", "timestamp": asyncio.get_event_loop().time()}

@app.post(config.WEBHOOK_PATH)
async def cryptopay_webhook(
    request: Request,
    crypto_pay_api_signature: Optional[str] = Header(None)
):
    """
    Вебхук от CryptoPay
    
    Документация: https://help.crypt.bot/crypto-pay-api#webhooks
    """
    # Получаем тело запроса
    body = await request.body()
    
    # Логируем входящий запрос
    logger.info(f"Webhook received: {body[:200]}...")
    
    # Проверяем подпись
    if not signature_verifier.verify_cryptopay_signature(
        body,
        crypto_pay_api_signature or ""
    ):
        logger.warning("Invalid webhook signature")
        raise HTTPException(status_code=401, detail="Invalid signature")
    
    try:
        # Парсим JSON
        data = await request.json()
        
        # Обрабатываем вебхук
        result = await webhook_handler.process_webhook(data)
        
        if result:
            return JSONResponse(
                content={"ok": True, "message": "Webhook processed"},
                status_code=200
            )
        else:
            return JSONResponse(
                content={"ok": False, "message": "Webhook processing failed"},
                status_code=500
            )
            
    except Exception as e:
        logger.error(f"Webhook processing error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/test-webhook")
async def test_webhook(request: Request):
    """Тестовый эндпоинт для отладки"""
    body = await request.body()
    logger.info(f"Test webhook: {body}")
    
    try:
        data = await request.json()
        logger.info(f"Test webhook JSON: {data}")
    except:
        pass
    
    return {"ok": True, "message": "Test webhook received"}

def start_webhook_server():
    """Запуск вебхук-сервера в отдельном потоке"""
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=config.WEBHOOK_PORT,
        log_level="info"
    )

if __name__ == "__main__":
    start_webhook_server()