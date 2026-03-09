import asyncio
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes

# Токен вашего бота (получите у @BotFather)
BOT_TOKEN = "8508472277:AAH8GZS6B5iwY2jQDng2_9wGQjZT4RU6J1Y"

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик команды /start"""
    await update.message.reply_text(
        "Привет! Отправь мне premium эмодзи, и я покажу их ID.\n"
        "Можно отправлять несколько эмодзи в одном сообщении."
    )

async def handle_emoji(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик сообщений с эмодзи"""
    message = update.message
    
    # Проверяем, есть ли в сообщении entities (специальные сущности)
    if not message.entities:
        await message.reply_text("Пожалуйста, отправьте premium эмодзи")
        return
    
    # Собираем все custom_emoji из сообщения
    custom_emoji_ids = []
    
    for entity in message.entities:
        if entity.type == "custom_emoji":
            custom_emoji_ids.append(entity.custom_emoji_id)
    
    # Если нашли custom_emoji
    if custom_emoji_ids:
        # Формируем ответ
        response_lines = []
        for emoji_id in custom_emoji_ids:
            response_lines.append(f"✅ - {emoji_id}")
        
        await message.reply_text("\n".join(response_lines))
    else:
        await message.reply_text("В сообщении не найдено premium эмодзи")

def main():
    """Главная функция"""
    # Создаем event loop вручную
    try:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
    except RuntimeError:
        # Если loop уже существует, используем существующий
        loop = asyncio.get_event_loop()
    
    # Создаем приложение БЕЗ Job Queue (который вызывает проблему)
    application = (
        Application.builder()
        .token(BOT_TOKEN)
        .job_queue(None)  # Отключаем Job Queue
        .build()
    )
    
    # Добавляем обработчики
    application.add_handler(CommandHandler("start", start))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_emoji))
    
    # Запускаем бота
    print("Бот запущен...")
    
    # Используем run_polling с правильной настройкой
    application.run_polling(
        allowed_updates=Update.ALL_TYPES,
        close_loop=False  # Не закрываем loop после завершения
    )

if __name__ == "__main__":
    main()