import re
import random
import string
from datetime import datetime
from typing import Optional, Tuple
from loguru import logger
from config import config

def generate_deal_id() -> str:
    """Генерация ID сделки"""
    digits = ''.join(random.choices(string.digits, k=3))
    return f"GSK{digits}"

def format_number(num: float) -> str:
    """Форматирование числа с пробелами"""
    return f"{num:,.0f}".replace(",", " ")

def parse_reputation_message(text: str) -> Optional[Tuple[str, str, Optional[float]]]:
    """Парсинг сообщения с репутацией"""
    if not text:
        return None
    
    text = text.strip()
    text_lower = text.lower()
    
    # Ищем username
    username_match = re.search(r'@(\w+)', text)
    if not username_match:
        return None
    
    username = username_match.group(1)
    
    # Ищем +реп или -реп
    rep_match = re.search(r'([+-])\s*(?:реп|rep)', text_lower)
    if not rep_match:
        return None
    
    rep_type = rep_match.group(1)
    
    # Ищем сумму
    amount = None
    amount_patterns = [
        r'(\d+(?:\.\d+)?)\s*\$',
        r'(\d+(?:\.\d+)?)\s*usd',
        r'\$\s*(\d+(?:\.\d+)?)',
        r'usd\s*(\d+(?:\.\d+)?)',
    ]
    
    for pattern in amount_patterns:
        amount_match = re.search(pattern, text_lower)
        if amount_match:
            try:
                for group in amount_match.groups():
                    if group and group.replace('.', '').replace(',', '').isdigit():
                        clean_group = group.replace(',', '.')
                        amount = float(clean_group)
                        break
            except:
                pass
            break
    
    return username, rep_type, amount

def format_datetime(dt: datetime) -> str:
    """Форматирование даты"""
    return dt.strftime("%d.%m.%Y %H:%M")

def get_commission_amount(amount: float) -> float:
    """Расчет комиссии"""
    return amount * (config.COMMISSION_PERCENT / 100)

def escape_markdown(text: str) -> str:
    """Экранирование Markdown символов"""
    special_chars = ['_', '*', '[', ']', '(', ')', '~', '`', '>', '#', '+', '-', '=', '|', '{', '}', '.', '!']
    for char in special_chars:
        text = text.replace(char, f'\\{char}')
    return text