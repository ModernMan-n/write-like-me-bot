from aiogram import Router, F
from aiogram.filters import Command
from aiogram.types import Message
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup

from database.db import async_session, get_or_create_user, save_style_profile
from ai import ai_provider

router = Router()

MIN_MESSAGES = 5       # минимум сообщений
MIN_WORDS = 50         # минимум слов суммарно


class StyleStates(StatesGroup):
    collecting = State()   # собираем сообщения от пользователя


@router.message(Command("newstyle"))
async def cmd_newstyle(message: Message, state: FSMContext):
    await state.set_state(StyleStates.collecting)
    await state.update_data(messages=[])
    await message.answer(
        "Окей, загружаем новый стиль.\n\n"
        "Пришли мне свои сообщения, посты или заметки — "
        "чем больше, тем точнее получится.\n\n"
        "Когда закончишь — напиши /done"
    )


@router.message(StyleStates.collecting, F.text)
async def collect_messages(message: Message, state: FSMContext):
    """Собираем сообщения пока пользователь не напишет /done."""
    if message.text.startswith("/"):
        return  # команды обрабатываем отдельно

    data = await state.get_data()
    messages: list[str] = data.get("messages", [])
    messages.append(message.text.strip())
    await state.update_data(messages=messages)

    total_words = sum(len(m.split()) for m in messages)

    if total_words >= 200:
        await message.answer(
            f"✅ Собрано {len(messages)} сообщений (~{total_words} слов). "
            "Уже хватит! Напиши /done чтобы создать профиль, "
            "или продолжай добавлять."
        )
    else:
        remaining = 200 - total_words
        await message.answer(
            f"Принял. Слов: ~{total_words}/200. "
            f"Добавь ещё примерно {remaining} слов для точного анализа.",
            disable_notification=True,
        )


@router.message(StyleStates.collecting, Command("done"))
async def cmd_done(message: Message, state: FSMContext):
    data = await state.get_data()
    messages: list[str] = data.get("messages", [])
    total_words = sum(len(m.split()) for m in messages)

    if len(messages) < MIN_MESSAGES or total_words < MIN_WORDS:
        await message.answer(
            f"Маловато материала: {len(messages)} сообщений, ~{total_words} слов.\n"
            f"Нужно минимум {MIN_MESSAGES} сообщений и {MIN_WORDS} слов. "
            "Добавь ещё!"
        )
        return

    await state.clear()
    thinking_msg = await message.answer("🔍 Анализирую твой стиль...")

    try:
        profile_text = await ai_provider.analyze_style(messages)

        async with async_session() as session:
            await get_or_create_user(session, telegram_id=message.from_user.id)
            await save_style_profile(session, message.from_user.id, messages, profile_text)

        await thinking_msg.delete()
        await message.answer(
            f"<b>Твой стиль:</b>\n\n{profile_text}\n\n"
            "Профиль сохранён! Теперь можешь переписывать тексты.\n"
            "✍️ /rewrite — переписать текст под твой стиль",
            parse_mode="HTML",
        )

    except Exception as e:
        await thinking_msg.delete()
        await message.answer(
            "Что-то пошло не так при анализе. Попробуй ещё раз /newstyle"
        )
        raise e


# Точка входа без команды — если у пользователя нет профиля
# и он просто пишет текст (первое взаимодействие)
@router.message(F.text & ~F.text.startswith("/"))
async def handle_plain_text(message: Message, state: FSMContext):
    """
    Если пользователь прислал текст без команды и не в состоянии FSM —
    предлагаем начать загрузку стиля.
    """
    current_state = await state.get_state()
    if current_state is not None:
        return  # уже в каком-то состоянии, другой хендлер разберётся

    async with async_session() as session:
        await get_or_create_user(session, telegram_id=message.from_user.id)
        profile = await get_active_profile_import(session, message.from_user.id)

    if profile is None:
        # Нет профиля — начинаем сбор стиля
        await state.set_state(StyleStates.collecting)
        await state.update_data(messages=[message.text.strip()])
        total_words = len(message.text.split())
        await message.answer(
            "Понял, начинаю собирать твой стиль!\n\n"
            f"Принял первое сообщение (~{total_words} слов). "
            "Продолжай присылать — мне нужно минимум 200 слов. "
            "Когда закончишь — /done"
        )


# Импортируем здесь чтобы избежать циклических импортов
from database.db import get_active_profile as get_active_profile_import
