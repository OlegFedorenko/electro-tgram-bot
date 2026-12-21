import asyncio
import logging
import os
import sys

from aiogram import Bot, Dispatcher
from dotenv import load_dotenv

from bot.handlers import router


async def run(token: str) -> None:
    bot = Bot(token=token)
    dp = Dispatcher()
    dp.include_router(router)
    await dp.start_polling(bot)


def main() -> None:
    load_dotenv()
    logging.basicConfig(level=logging.INFO)
    token = os.getenv("BOT_TOKEN")
    if not token:
        sys.exit("BOT_TOKEN не задано. Створіть файл .env на основі .env.example.")
    asyncio.run(run(token))


if __name__ == "__main__":
    main()
