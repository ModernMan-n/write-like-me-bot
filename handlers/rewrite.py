from aiogram import Router, F
from aiogram.filters import Command
from aiogram.types import Message
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup

from database.db import (
    async_session, get_or_create_user, get_active_profile,
    can_rewrite, increment_rewrite_count, save_rewrite,
)
from ai import ai_provider
from config import settings

router = Router()


class RewriteStates(StatesGroup):
    waiting_for_text = State()


@router.message(Command("rewrite"))
async def cmd_rewrite(message: Message, state: FSMContext):
    async with async_session() as session:
        user = await get_or_create_user(session, telegram_id=message.from_user.id)
        profile = await get_active_profile(session, user.id)

        if not profile:
            await message.answer(
                "Сначала нужно загрузить твой стиль.\n"
                "Просто пришли несколько своих сообщений или постов 👇"
            )
            return

        allowed = await can_rewrite(session, user)

    if not allowed:
        await message.answer(
            f"На сегодня лимит исчерпан ({settings.free_rewrites_per_day}/день).\n\n"
            "⭐ Оформи Pro — безлимитные рерайты за "
            f"{settings.pro_price_rub}₽/месяц\n"
            "/subscribe — оформить подписку"
        )
        return

    await state.set_state(RewriteStates.waiting_for_text)

    async with async_session() as session:
        user = await get_or_create_user(session, telegram_id=message.from_user.id)
        is_pro = user.is_pro

    limit_note = (
        "" if is_pro
        else f"\n\n<i>Бесплатный план: до {settings.free_max_chars} символов. "
             f"Больше — /subscribe</i>"
    )
    await message.answer(
        f"Пришли текст который хочешь переписать 👇\n\n"
        f"<i>(можно вставить GPT-шный текст, статью, пост — что угодно)</i>"
        f"{limit_note}",
        parse_mode="HTML",
    )


@router.message(RewriteStates.waiting_for_text, F.text)
async def process_rewrite(message: Message, state: FSMContext):
    await state.clear()

    original_text = message.text.strip()
    if len(original_text) < 20:
        await message.answer("Слишком короткий текст. Пришли что-нибудь посущественнее.")
        return

    # Проверка лимита символов для бесплатных пользователей
    async with async_session() as session:
        user = await get_or_create_user(session, telegram_id=message.from_user.id)

    if not user.is_pro and len(original_text) > settings.free_max_chars:
        await message.answer(
            f"Текст слишком длинный: <b>{len(original_text)} символов</b>.\n"
            f"Бесплатный план — до <b>{settings.free_max_chars} символов</b>.\n\n"
            f"⭐ Оформи Pro и переписывай тексты любой длины — "
            f"{settings.pro_price_rub}₽/мес\n"
            "/subscribe — оформить",
            parse_mode="HTML",
        )
        return

    thinking_msg = await message.answer("✍️ Переписываю под твой стиль...")

    try:
        async with async_session() as session:
            user = await get_or_create_user(session, telegram_id=message.from_user.id)
            profile = await get_active_profile(session, user.id)

            if not profile:
                await thinking_msg.delete()
                await message.answer("Профиль стиля не найден. Загрузи стиль заново: /newstyle")
                return

            # Проверяем лимит ещё раз (мог пройти момент)
            allowed = await can_rewrite(session, user)
            if not allowed:
                await thinking_msg.delete()
                await message.answer(
                    f"Лимит исчерпан. /subscribe — оформить Pro"
                )
                return

            rewritten = await ai_provider.rewrite(original_text, profile.messages)

            await increment_rewrite_count(session, user.id)
            await save_rewrite(session, user.id, original_text, rewritten)

            # Считаем остаток
            remaining = settings.free_rewrites_per_day - (user.daily_rewrites_count + 1)
            remaining_text = (
                "" if user.is_pro
                else f"\n\n<i>Осталось сегодня: {max(0, remaining)} из {settings.free_rewrites_per_day}</i>"
            )

        await thinking_msg.delete()
        await message.answer(
            f"<b>Готово:</b>\n\n{rewritten}{remaining_text}",
            parse_mode="HTML",
        )

    except Exception as e:
        await thinking_msg.delete()
        await message.answer("Что-то пошло не так. Попробуй ещё раз /rewrite")
        raise e
