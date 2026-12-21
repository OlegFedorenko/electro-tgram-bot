import asyncio
import logging
import os
import sys

from aiogram import Bot, Dispatcher
from aiogram.enums import ParseMode
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError
from dotenv import load_dotenv

from bot import cek, commands, notifier
from bot.handlers import router
from bot.state import State

DEFAULT_INTERVAL = 300


def get_interval() -> float:
    try:
        value = float(os.getenv("CHECK_INTERVAL_SECONDS", DEFAULT_INTERVAL))
    except ValueError:
        return DEFAULT_INTERVAL
    return value if value > 0 else DEFAULT_INTERVAL


async def on_startup(bot: Bot, dispatcher: Dispatcher, state: State, interval: float) -> None:
    await bot.set_my_commands(commands.COMMANDS)

    async def send(chat_id: int, text: str) -> None:
        try:
            await bot.send_message(chat_id, text, parse_mode=ParseMode.HTML, disable_web_page_preview=True)
        except TelegramForbiddenError as e:
            raise notifier.ChatGone() from e
        except TelegramBadRequest as e:
            if "chat not found" in str(e).lower():
                raise notifier.ChatGone() from e
            raise

    dispatcher["notifier_task"] = asyncio.create_task(
        notifier.run_loop(state, cek.fetch_cycle_posts, send, interval)
    )


async def on_shutdown(dispatcher: Dispatcher) -> None:
    task = dispatcher.get("notifier_task")
    if task:
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)


async def run(token: str) -> None:
    bot = Bot(token=token)
    dp = Dispatcher()
    dp.include_router(router)
    dp.workflow_data.update(state=State(), interval=get_interval())
    dp.startup.register(on_startup)
    dp.shutdown.register(on_shutdown)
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
