import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import BotCommand

from config import settings
from database.db import init_db
from handlers import start, style, rewrite, payment

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


async def set_bot_commands(bot: Bot):
    commands = [
        BotCommand(command="start", description="Начать / главное меню"),
        BotCommand(command="rewrite", description="Переписать текст под мой стиль"),
        BotCommand(command="newstyle", description="Загрузить новый стиль"),
        BotCommand(command="status", description="Мой профиль и статус"),
        BotCommand(command="subscribe", description="Оформить Pro подписку"),
        BotCommand(command="done", description="Завершить загрузку стиля"),
    ]
    await bot.set_my_commands(commands)


async def main():
    logger.info("Starting Write Like Me bot...")

    # Инициализируем БД
    await init_db()
    logger.info("Database initialized")

    bot = Bot(token=settings.bot_token)
    dp = Dispatcher(storage=MemoryStorage())

    # Регистрируем роутеры (порядок важен)
    dp.include_router(start.router)
    dp.include_router(payment.router)
    dp.include_router(rewrite.router)
    dp.include_router(style.router)   # style последний — ловит любой текст

    await set_bot_commands(bot)

    logger.info("Bot is running. Press Ctrl+C to stop.")
    await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())


if __name__ == "__main__":
    asyncio.run(main())
