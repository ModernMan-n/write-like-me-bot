from aiogram import Router
from aiogram.filters import CommandStart, Command
from aiogram.types import Message

from database.db import async_session, get_or_create_user, get_active_profile

router = Router()


@router.message(CommandStart())
async def cmd_start(message: Message):
    async with async_session() as session:
        user = await get_or_create_user(
            session,
            telegram_id=message.from_user.id,
            username=message.from_user.username,
            first_name=message.from_user.first_name,
        )
        profile = await get_active_profile(session, user.id)

    name = message.from_user.first_name or "друг"

    if profile:
        await message.answer(
            f"Привет, {name}! Твой стиль уже загружен.\n\n"
            "Что хочешь сделать?\n"
            "✍️ /rewrite — переписать текст под твой стиль\n"
            "📊 /status — посмотреть свой профиль\n"
            "🔄 /newstyle — загрузить новый стиль\n"
            "⭐ /subscribe — убрать лимиты (Pro)"
        )
    else:
        await message.answer(
            f"Привет, {name}! Я переписываю AI-тексты в твоём стиле.\n\n"
            "Чтобы начать, пришли мне <b>10+ своих сообщений или постов</b> — "
            "я пойму как ты пишешь.\n\n"
            "Просто скопируй и вставь их сюда одним или несколькими сообщениями 👇",
            parse_mode="HTML",
        )


@router.message(Command("status"))
async def cmd_status(message: Message):
    async with async_session() as session:
        user = await get_or_create_user(session, telegram_id=message.from_user.id)
        profile = await get_active_profile(session, user.id)

    if not profile:
        await message.answer(
            "У тебя пока нет стилевого профиля.\n"
            "Пришли свои сообщения и я его создам!"
        )
        return

    status_icon = "⭐ Pro" if user.is_pro else f"🆓 Бесплатно ({user.daily_rewrites_count}/5 сегодня)"

    await message.answer(
        f"<b>Твой профиль</b>\n\n"
        f"{profile.profile_text}\n\n"
        f"<b>Тариф:</b> {status_icon}\n\n"
        "✍️ /rewrite — переписать текст\n"
        "⭐ /subscribe — получить Pro",
        parse_mode="HTML",
    )
