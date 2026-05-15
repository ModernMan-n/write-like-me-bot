from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery

from config import settings
from database.db import (
    async_session, get_or_create_user,
    create_subscription, get_subscription_by_payment,
    confirm_subscription, activate_pro,
)
from payments.yookassa_provider import create_payment, check_payment_status

router = Router()


@router.message(Command("subscribe"))
async def cmd_subscribe(message: Message):
    async with async_session() as session:
        user = await get_or_create_user(session, telegram_id=message.from_user.id)

        if user.is_pro:
            from datetime import timezone
            from datetime import datetime
            expires = user.pro_expires_at
            if expires:
                expires_str = expires.strftime("%d.%m.%Y")
                await message.answer(f"У тебя уже есть Pro до {expires_str} ⭐")
            else:
                await message.answer("У тебя уже есть Pro ⭐")
            return

    try:
        payment = create_payment(user_id=message.from_user.id)

        async with async_session() as session:
            await create_subscription(
                session,
                user_id=message.from_user.id,
                payment_id=payment.payment_id,
                amount_rub=settings.pro_price_rub,
            )

        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(
                text=f"💳 Оплатить {settings.pro_price_rub}₽",
                url=payment.confirmation_url,
            )],
            [InlineKeyboardButton(
                text="✅ Я оплатил",
                callback_data=f"check_payment:{payment.payment_id}",
            )],
        ])

        await message.answer(
            f"<b>Write Like Me — Pro</b>\n\n"
            f"• Безлимитные рерайты\n"
            f"• Несколько стилей\n"
            f"• Длинные тексты\n\n"
            f"<b>Цена:</b> {settings.pro_price_rub}₽/месяц\n\n"
            "Нажми кнопку ниже для оплаты. "
            "После оплаты нажми «Я оплатил» — активирую сразу.",
            parse_mode="HTML",
            reply_markup=keyboard,
        )

    except Exception as e:
        await message.answer("Не удалось создать платёж. Попробуй позже.")
        raise e


@router.callback_query(lambda c: c.data and c.data.startswith("check_payment:"))
async def check_payment_callback(callback: CallbackQuery):
    payment_id = callback.data.split(":", 1)[1]

    await callback.answer("Проверяю платёж...")

    try:
        status = check_payment_status(payment_id)

        if status == "succeeded":
            async with async_session() as session:
                sub = await get_subscription_by_payment(session, payment_id)

                if sub and sub.status != "succeeded":
                    await confirm_subscription(session, payment_id)
                    await activate_pro(session, callback.from_user.id)

            await callback.message.edit_text(
                "⭐ <b>Pro активирован!</b>\n\n"
                "Теперь у тебя безлимитные рерайты.\n"
                "✍️ /rewrite — переписать текст",
                parse_mode="HTML",
            )

        elif status == "pending":
            await callback.message.answer(
                "Платёж ещё не прошёл. Подожди пару минут и нажми «Я оплатил» снова."
            )

        elif status == "canceled":
            await callback.message.answer(
                "Платёж отменён. Если хочешь попробовать снова — /subscribe"
            )

    except Exception as e:
        await callback.message.answer("Не удалось проверить статус. Попробуй позже.")
        raise e
