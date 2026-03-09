from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.utils.keyboard import InlineKeyboardBuilder
from typing import Optional

from utils.emoji import PREMIUM_EMOJI

# ==================== ГЛАВНОЕ МЕНЮ ====================

def get_main_keyboard() -> InlineKeyboardMarkup:
    """Главное меню с премиум эмодзи"""
    builder = InlineKeyboardBuilder()
    
    # Первый ряд: Создать сделку
    builder.row(InlineKeyboardButton(
        text=" Создать сделку",
        icon_custom_emoji_id=PREMIUM_EMOJI["⚡"],
        callback_data="create_deal"
    ), width=1)
    
    # Второй ряд: Профиль и Репутация
    builder.row(
        InlineKeyboardButton(
            text=" Профиль",
            icon_custom_emoji_id=PREMIUM_EMOJI["👤"],
            callback_data="my_profile"
        ),
        InlineKeyboardButton(
            text=" Репутация",
            icon_custom_emoji_id=PREMIUM_EMOJI["⭐"],
            callback_data="my_reputation"
        ),
        width=2
    )
    
    # Третий ряд: Баланс и Депозиты
    builder.row(
        InlineKeyboardButton(
            text=" Баланс",
            icon_custom_emoji_id=PREMIUM_EMOJI["💰"],
            callback_data="my_balance"
        ),
        InlineKeyboardButton(
            text=" Депозиты",
            icon_custom_emoji_id=PREMIUM_EMOJI["💳"],
            callback_data="deposits"
        ),
        width=2
    )
    
    # Четвёртый ряд: Поддержка и Дополнительно
    builder.row(
        InlineKeyboardButton(
            text=" Поддержка",
            icon_custom_emoji_id=PREMIUM_EMOJI["📞"],
            callback_data="support"
        ),
        InlineKeyboardButton(
            text=" Дополнительно",
            icon_custom_emoji_id=PREMIUM_EMOJI["🆕"],
            callback_data="additional"
        ),
        width=2
    )
    
    # Пятый ряд: Админ панель
    builder.row(InlineKeyboardButton(
        text=" Админ панель",
        icon_custom_emoji_id=PREMIUM_EMOJI["⚙️"],
        callback_data="admin_panel"
    ), width=1)
    
    return builder.as_markup()


# ==================== НАВИГАЦИЯ ====================

def get_back_keyboard(callback_data: str = "main_menu") -> InlineKeyboardMarkup:
    """Кнопка назад"""
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(
        text=" Назад",
        icon_custom_emoji_id=PREMIUM_EMOJI["◀️"],
        callback_data=callback_data
    ), width=1)
    return builder.as_markup()

def get_back_to_main_keyboard() -> InlineKeyboardMarkup:
    """Кнопка возврата в главное меню"""
    return get_back_keyboard("main_menu")

def get_cancel_keyboard() -> InlineKeyboardMarkup:
    """Кнопка отмены"""
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(
        text=" Отмена",
        icon_custom_emoji_id=PREMIUM_EMOJI["❌"],
        callback_data="main_menu"
    ), width=1)
    return builder.as_markup()


# ==================== ПРОФИЛЬ И БАЛАНС ====================

def get_profile_keyboard() -> InlineKeyboardMarkup:
    """Кнопки в профиле"""
    builder = InlineKeyboardBuilder()
    
    builder.row(
        InlineKeyboardButton(
            text=" Баланс",
            icon_custom_emoji_id=PREMIUM_EMOJI["💰"],
            callback_data="my_balance"
        ),
        InlineKeyboardButton(
            text=" Отзывы",
            icon_custom_emoji_id=PREMIUM_EMOJI["⭐"],
            callback_data="my_reputation"
        ),
        width=2
    )
    
    builder.row(InlineKeyboardButton(
        text=" Назад",
        icon_custom_emoji_id=PREMIUM_EMOJI["◀️"],
        callback_data="main_menu"
    ), width=1)
    
    return builder.as_markup()

def get_balance_keyboard(has_balance: bool = False) -> InlineKeyboardMarkup:
    """Кнопки в балансе"""
    builder = InlineKeyboardBuilder()
    
    if has_balance:
        builder.row(InlineKeyboardButton(
            text=" Запросить вывод",
            icon_custom_emoji_id=PREMIUM_EMOJI["💸"],
            callback_data="request_withdraw"
        ), width=1)
    
    builder.row(
        InlineKeyboardButton(
            text=" Депозиты",
            icon_custom_emoji_id=PREMIUM_EMOJI["💳"],
            callback_data="deposits"
        ),
        InlineKeyboardButton(
            text=" Назад",
            icon_custom_emoji_id=PREMIUM_EMOJI["◀️"],
            callback_data="main_menu"
        ),
        width=2
    )
    
    return builder.as_markup()


# ==================== ДЕПОЗИТЫ ====================

def get_deposit_keyboard() -> InlineKeyboardMarkup:
    """Меню депозитов"""
    builder = InlineKeyboardBuilder()
    
    builder.row(InlineKeyboardButton(
        text=" Внести депозит",
        icon_custom_emoji_id=PREMIUM_EMOJI["➕"],
        callback_data="deposit_add"
    ), width=1)
    
    builder.row(InlineKeyboardButton(
        text=" Вывести депозит",
        icon_custom_emoji_id=PREMIUM_EMOJI["➖"],
        callback_data="deposit_withdraw"
    ), width=1)
    
    builder.row(InlineKeyboardButton(
        text=" Актуальные депозиты",
        icon_custom_emoji_id=PREMIUM_EMOJI["📋"],
        callback_data="deposit_list"
    ), width=1)
    
    builder.row(InlineKeyboardButton(
        text=" В главное меню",
        icon_custom_emoji_id=PREMIUM_EMOJI["◀️"],
        callback_data="main_menu"
    ), width=1)
    
    return builder.as_markup()

def get_deposit_confirm_keyboard(amount: float) -> InlineKeyboardMarkup:
    """Подтверждение внесения депозита"""
    builder = InlineKeyboardBuilder()
    
    builder.row(InlineKeyboardButton(
        text=f" Подтвердить {amount}$",
        icon_custom_emoji_id=PREMIUM_EMOJI["✅"],
        callback_data=f"deposit_confirm_{amount}"
    ), width=1)
    
    builder.row(InlineKeyboardButton(
        text=" Отмена",
        icon_custom_emoji_id=PREMIUM_EMOJI["❌"],
        callback_data="deposits"
    ), width=1)
    
    return builder.as_markup()

def get_deposit_withdraw_confirm_keyboard(deposit_id: int) -> InlineKeyboardMarkup:
    """Подтверждение вывода депозита"""
    builder = InlineKeyboardBuilder()
    
    builder.row(InlineKeyboardButton(
        text=" Подтвердить вывод",
        icon_custom_emoji_id=PREMIUM_EMOJI["✅"],
        callback_data=f"withdraw_confirm_{deposit_id}"
    ), width=1)
    
    builder.row(InlineKeyboardButton(
        text=" Отмена",
        icon_custom_emoji_id=PREMIUM_EMOJI["❌"],
        callback_data="deposits"
    ), width=1)
    
    return builder.as_markup()


# ==================== СДЕЛКИ ====================

def get_deal_role_keyboard() -> InlineKeyboardMarkup:
    """Выбор роли в сделке"""
    builder = InlineKeyboardBuilder()
    
    builder.row(
        InlineKeyboardButton(
            text=" Покупатель",
            icon_custom_emoji_id=PREMIUM_EMOJI["💰"],
            callback_data="deal_role_buyer"
        ),
        InlineKeyboardButton(
            text=" Продавец",
            icon_custom_emoji_id=PREMIUM_EMOJI["📦"],
            callback_data="deal_role_seller"
        ),
        width=2
    )
    
    builder.row(InlineKeyboardButton(
        text=" Отмена",
        icon_custom_emoji_id=PREMIUM_EMOJI["❌"],
        callback_data="main_menu"
    ), width=1)
    
    return builder.as_markup()

def get_deal_navigation_keyboard(step: int) -> InlineKeyboardMarkup:
    """Навигация при создании сделки"""
    builder = InlineKeyboardBuilder()
    
    if step > 1:
        builder.row(InlineKeyboardButton(
            text=" Назад",
            icon_custom_emoji_id=PREMIUM_EMOJI["◀️"],
            callback_data=f"deal_back_{step}"
        ), width=1)
    
    builder.row(InlineKeyboardButton(
        text=" Отмена",
        icon_custom_emoji_id=PREMIUM_EMOJI["❌"],
        callback_data="main_menu"
    ), width=1)
    
    return builder.as_markup()

def get_deal_confirm_keyboard() -> InlineKeyboardMarkup:
    """Подтверждение создания сделки"""
    builder = InlineKeyboardBuilder()
    
    builder.row(InlineKeyboardButton(
        text=" Подтвердить",
        icon_custom_emoji_id=PREMIUM_EMOJI["✅"],
        callback_data="deal_confirm"
    ), width=1)
    
    builder.row(
        InlineKeyboardButton(
            text=" Редактировать",
            icon_custom_emoji_id=PREMIUM_EMOJI["✏️"],
            callback_data="deal_edit"
        ),
        InlineKeyboardButton(
            text=" Отмена",
            icon_custom_emoji_id=PREMIUM_EMOJI["❌"],
            callback_data="main_menu"
        ),
        width=2
    )
    
    return builder.as_markup()

def get_payment_keyboard(pay_url: str, deal_id: str) -> InlineKeyboardMarkup:
    """Клавиатура для оплаты"""
    builder = InlineKeyboardBuilder()
    
    builder.row(InlineKeyboardButton(
        text=" Оплатить через CryptoBot",
        icon_custom_emoji_id=PREMIUM_EMOJI["💰"],
        url=pay_url
    ), width=1)
    
    builder.row(InlineKeyboardButton(
        text=" Проверить оплату",
        icon_custom_emoji_id=PREMIUM_EMOJI["🔄"],
        callback_data=f"check_payment_{deal_id}"
    ), width=1)
    
    builder.row(InlineKeyboardButton(
        text=" Отмена",
        icon_custom_emoji_id=PREMIUM_EMOJI["❌"],
        callback_data=f"cancel_payment_{deal_id}"
    ), width=1)
    
    return builder.as_markup()

def get_deal_action_keyboard(deal_id: str) -> InlineKeyboardMarkup:
    """Кнопки для сделки (принять/отклонить)"""
    builder = InlineKeyboardBuilder()
    
    builder.row(
        InlineKeyboardButton(
            text=" Принять",
            icon_custom_emoji_id=PREMIUM_EMOJI["✅"],
            callback_data=f"deal_accept_{deal_id}"
        ),
        InlineKeyboardButton(
            text=" Отклонить",
            icon_custom_emoji_id=PREMIUM_EMOJI["❌"],
            callback_data=f"deal_reject_{deal_id}"
        ),
        width=2
    )
    
    return builder.as_markup()

def get_goods_sent_keyboard(deal_id: str) -> InlineKeyboardMarkup:
    """Кнопка 'Товар передан' для продавца"""
    builder = InlineKeyboardBuilder()
    
    builder.row(InlineKeyboardButton(
        text=" Товар передан",
        icon_custom_emoji_id=PREMIUM_EMOJI["📦"],
        callback_data=f"deal_goods_sent_{deal_id}"
    ), width=1)
    
    builder.row(InlineKeyboardButton(
        text=" Открыть спор",
        icon_custom_emoji_id=PREMIUM_EMOJI["⚖️"],
        callback_data=f"deal_dispute_{deal_id}"
    ), width=1)
    
    return builder.as_markup()

def get_confirm_receipt_keyboard(deal_id: str) -> InlineKeyboardMarkup:
    """Кнопки подтверждения получения товара"""
    builder = InlineKeyboardBuilder()
    
    builder.row(
        InlineKeyboardButton(
            text=" Товар получен",
            icon_custom_emoji_id=PREMIUM_EMOJI["✅"],
            callback_data=f"deal_confirm_receipt_{deal_id}"
        ),
        InlineKeyboardButton(
            text=" Открыть спор",
            icon_custom_emoji_id=PREMIUM_EMOJI["⚖️"],
            callback_data=f"deal_dispute_{deal_id}"
        ),
        width=2
    )
    
    return builder.as_markup()


# ==================== РЕПУТАЦИЯ ====================

def get_reputation_keyboard(
    user_id: int,
    current_page: int = 1,
    total_pages: int = 1,
    tab: str = "positive"
) -> InlineKeyboardMarkup:
    """Клавиатура для просмотра репутации"""
    builder = InlineKeyboardBuilder()
    
    # Вкладки
    builder.row(
        InlineKeyboardButton(
            text=" Положительные",
            icon_custom_emoji_id=PREMIUM_EMOJI["👍"],
            callback_data=f"rep_tab_positive_{user_id}"
        ),
        InlineKeyboardButton(
            text=" Отрицательные",
            icon_custom_emoji_id=PREMIUM_EMOJI["👎"],
            callback_data=f"rep_tab_negative_{user_id}"
        ),
        width=2
    )
    
    # Пагинация
    if total_pages > 1:
        nav_buttons = []
        
        if current_page > 1:
            nav_buttons.append(InlineKeyboardButton(
                text=f" {current_page-1}",
                icon_custom_emoji_id=PREMIUM_EMOJI["◀️"],
                callback_data=f"rep_page_{current_page-1}_{tab}_{user_id}"
            ))
        
        nav_buttons.append(InlineKeyboardButton(
            text=f" {current_page}/{total_pages}",
            icon_custom_emoji_id=PREMIUM_EMOJI["📋"],
            callback_data="ignore"
        ))
        
        if current_page < total_pages:
            nav_buttons.append(InlineKeyboardButton(
                text=f" {current_page+1}",
                icon_custom_emoji_id=PREMIUM_EMOJI["▶️"],
                callback_data=f"rep_page_{current_page+1}_{tab}_{user_id}"
            ))
        
        builder.row(*nav_buttons, width=len(nav_buttons))
    
    # Кнопка назад
    builder.row(InlineKeyboardButton(
        text=" Назад",
        icon_custom_emoji_id=PREMIUM_EMOJI["◀️"],
        callback_data="main_menu"
    ), width=1)
    
    return builder.as_markup()

def get_rep_link_keyboard(user_id: int) -> InlineKeyboardMarkup:
    """Кнопка для перехода в бота из группы"""
    from config import config
    
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(
        text=" Показать репутацию",
        icon_custom_emoji_id=PREMIUM_EMOJI["📋"],
        url=f"https://t.me/{config.BOT_USERNAME}?start=rep_{user_id}"
    ), width=1)
    
    return builder.as_markup()


# ==================== ПОДДЕРЖКА ====================

def get_support_keyboard(support_username: str) -> InlineKeyboardMarkup:
    """Клавиатура поддержки"""
    builder = InlineKeyboardBuilder()
    
    builder.row(InlineKeyboardButton(
        text=" Написать в поддержку",
        icon_custom_emoji_id=PREMIUM_EMOJI["📞"],
        url=f"https://t.me/{support_username}"
    ), width=1)
    
    builder.row(InlineKeyboardButton(
        text=" Часто задаваемые вопросы",
        icon_custom_emoji_id=PREMIUM_EMOJI["❓"],
        callback_data="support_faq"
    ), width=1)
    
    builder.row(InlineKeyboardButton(
        text=" Назад",
        icon_custom_emoji_id=PREMIUM_EMOJI["◀️"],
        callback_data="main_menu"
    ), width=1)
    
    return builder.as_markup()


# ==================== АДМИНКА ====================

def get_admin_keyboard() -> InlineKeyboardMarkup:
    """Админ-панель"""
    builder = InlineKeyboardBuilder()
    
    builder.row(
        InlineKeyboardButton(
            text=" Статистика",
            icon_custom_emoji_id=PREMIUM_EMOJI["📊"],
            callback_data="admin_stats"
        ),
        InlineKeyboardButton(
            text=" Сделки",
            icon_custom_emoji_id=PREMIUM_EMOJI["📋"],
            callback_data="admin_deals"
        ),
        width=2
    )
    
    builder.row(
        InlineKeyboardButton(
            text=" Каналы",
            icon_custom_emoji_id=PREMIUM_EMOJI["📢"],
            callback_data="admin_channels"
        ),
        InlineKeyboardButton(
            text=" Комиссия",
            icon_custom_emoji_id=PREMIUM_EMOJI["⚙️"],
            callback_data="admin_commission"
        ),
        width=2
    )
    
    builder.row(
        InlineKeyboardButton(
            text=" Выводы",
            icon_custom_emoji_id=PREMIUM_EMOJI["💰"],
            callback_data="admin_withdrawals"
        ),
        InlineKeyboardButton(
            text=" Депозиты",
            icon_custom_emoji_id=PREMIUM_EMOJI["💳"],
            callback_data="admin_deposits"
        ),
        width=2
    )
    
    builder.row(
        InlineKeyboardButton(
            text=" Споры",
            icon_custom_emoji_id=PREMIUM_EMOJI["⚖️"],
            callback_data="admin_disputes"
        ),
        width=1
    )
    
    builder.row(InlineKeyboardButton(
        text=" Назад",
        icon_custom_emoji_id=PREMIUM_EMOJI["◀️"],
        callback_data="main_menu"
    ), width=1)
    
    return builder.as_markup()

def get_admin_deposit_keyboard(deposit_id: int) -> InlineKeyboardMarkup:
    """Клавиатура для обработки вывода депозита"""
    builder = InlineKeyboardBuilder()
    
    builder.row(
        InlineKeyboardButton(
            text=" Подтвердить вывод",
            icon_custom_emoji_id=PREMIUM_EMOJI["✅"],
            callback_data=f"admin_deposit_confirm_{deposit_id}"
        ),
        InlineKeyboardButton(
            text=" Отклонить",
            icon_custom_emoji_id=PREMIUM_EMOJI["❌"],
            callback_data=f"admin_deposit_reject_{deposit_id}"
        ),
        width=2
    )
    
    return builder.as_markup()


# ==================== ПОДПИСКИ ====================

def get_subscription_keyboard() -> InlineKeyboardMarkup:
    """Проверка подписки"""
    builder = InlineKeyboardBuilder()
    
    builder.row(InlineKeyboardButton(
        text=" Проверить подписку",
        icon_custom_emoji_id=PREMIUM_EMOJI["✅"],
        callback_data="check_subscription"
    ), width=1)
    
    return builder.as_markup()


# ==================== УТИЛИТЫ ====================

def get_confirm_keyboard(callback_data: str) -> InlineKeyboardMarkup:
    """Кнопка подтверждения"""
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(
        text=" Подтвердить",
        icon_custom_emoji_id=PREMIUM_EMOJI["✅"],
        callback_data=callback_data
    ), width=1)
    return builder.as_markup()

def get_yes_no_keyboard(yes_callback: str, no_callback: str) -> InlineKeyboardMarkup:
    """Кнопки Да/Нет"""
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(
            text=" Да",
            icon_custom_emoji_id=PREMIUM_EMOJI["✅"],
            callback_data=yes_callback
        ),
        InlineKeyboardButton(
            text=" Нет",
            icon_custom_emoji_id=PREMIUM_EMOJI["❌"],
            callback_data=no_callback
        ),
        width=2
    )
    return builder.as_markup()


# ==================== ЗАГРУЗКА ====================

ignore_keyboard = InlineKeyboardMarkup(inline_keyboard=[
    [InlineKeyboardButton(text="⏳ Загрузка...", callback_data="ignore")]
])