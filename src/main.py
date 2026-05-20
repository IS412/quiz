import asyncio
import logging
import os

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from dotenv import load_dotenv

from src.handlers.command_handlers import router as command_router
from src.handlers.file_handlers import router as file_router


def setup_logging() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )


def get_bot_token() -> str:
    load_dotenv()
    token = os.getenv("BOT_TOKEN", "").strip()
    if not token:
        raise RuntimeError("BOT_TOKEN is missing in .env")
    return token


async def main() -> None:
    setup_logging()
    token = get_bot_token()

    bot = Bot(token=token, default=DefaultBotProperties(parse_mode="HTML"))
    dp = Dispatcher()

    dp.include_router(command_router)
    dp.include_router(file_router)

    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
