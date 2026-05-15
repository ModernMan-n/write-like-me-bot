import uuid
from dataclasses import dataclass

from yookassa import Configuration, Payment

from config import settings

Configuration.account_id = settings.yookassa_shop_id
Configuration.secret_key = settings.yookassa_secret_key


@dataclass
class PaymentResult:
    payment_id: str
    confirmation_url: str


def create_payment(user_id: int) -> PaymentResult:
    """
    Создаёт платёж в ЮКассе.
    Возвращает payment_id и ссылку для оплаты.
    """
    idempotence_key = str(uuid.uuid4())

    payment = Payment.create(
        {
            "amount": {
                "value": str(settings.pro_price_rub) + ".00",
                "currency": "RUB",
            },
            "confirmation": {
                "type": "redirect",
                "return_url": "https://t.me/your_bot_username",  # Замени на своего бота
            },
            "capture": True,
            "description": settings.pro_description,
            "metadata": {
                "telegram_user_id": str(user_id),
            },
        },
        idempotence_key,
    )

    return PaymentResult(
        payment_id=payment.id,
        confirmation_url=payment.confirmation.confirmation_url,
    )


def check_payment_status(payment_id: str) -> str:
    """
    Проверяет статус платежа.
    Возвращает: 'succeeded' | 'pending' | 'canceled'
    """
    payment = Payment.find_one(payment_id)
    return payment.status
