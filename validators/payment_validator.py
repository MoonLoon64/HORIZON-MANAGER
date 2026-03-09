from typing import Optional, Tuple
from decimal import Decimal, ROUND_HALF_UP
from loguru import logger

class PaymentValidator:
    """Валидатор платежей"""
    
    @staticmethod
    def validate_payment_amount(
        expected_amount: float,
        paid_amount: float,
        currency: str = "USD",
        tolerance: float = 0.01
    ) -> Tuple[bool, Optional[str]]:
        """
        Проверка суммы платежа
        
        Returns: (is_valid, error_message)
        """
        try:
            # Округляем до 2 знаков
            expected = Decimal(str(expected_amount)).quantize(
                Decimal('0.01'), rounding=ROUND_HALF_UP
            )
            paid = Decimal(str(paid_amount)).quantize(
                Decimal('0.01'), rounding=ROUND_HALF_UP
            )
            
            # Проверяем с допуском
            difference = abs(expected - paid)
            
            if difference <= Decimal(str(tolerance)):
                return True, None
            
            return False, (
                f"Сумма платежа не совпадает. "
                f"Ожидалось: {expected} {currency}, "
                f"Получено: {paid} {currency}"
            )
            
        except Exception as e:
            logger.error(f"Payment amount validation error: {e}")
            return False, "Ошибка проверки суммы платежа"
    
    @staticmethod
    def validate_currency(
        expected_currency: str,
        paid_currency: str
    ) -> Tuple[bool, Optional[str]]:
        """
        Проверка валюты платежа
        """
        if expected_currency.upper() == paid_currency.upper():
            return True, None
        
        return False, (
            f"Валюта платежа не совпадает. "
            f"Ожидалось: {expected_currency}, "
            f"Получено: {paid_currency}"
        )
    
    @staticmethod
    def validate_deposit_amount(amount: float) -> Tuple[bool, Optional[str]]:
        """
        Проверка суммы депозита
        """
        if amount < 0.01:
            return False, "Минимальная сумма депозита: 10$"
        if amount > 10000:
            return False, "Максимальная сумма депозита: 10000$"
        return True, None
    
    @staticmethod
    def validate_withdraw_destination(destination: str) -> Tuple[bool, Optional[str]]:
        """
        Проверка реквизитов для вывода
        """
        if len(destination) < 5:
            return False, "Слишком короткие реквизиты"
        if len(destination) > 500:
            return False, "Слишком длинные реквизиты"
        return True, None

# Глобальный экземпляр
payment_validator = PaymentValidator()