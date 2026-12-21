from aiogram import Router
from aiogram.filters import Command, CommandStart
from aiogram.types import Message

from bot import cek
from bot.state import State

router = Router()


@router.message(CommandStart())
async def start(message: Message) -> None:
    name = message.from_user.first_name if message.from_user else "друже"
    await message.answer(f"Привіт, {name}! Я ехо-бот. Напиши щось, і я повторю. /help покаже команди.")


@router.message(Command("help"))
async def help_(message: Message) -> None:
    await message.answer("/start - привітання\n/help - список команд\n/light - останнє повідомлення ЦЕК про відключення, Дніпро, черга 5.2\n/subscribe - сповіщати про новий графік для черги 5.2\n/unsubscribe - вимкнути сповіщення\nБудь-який текст - повторю його")


@router.message(Command("light"))
async def light(message: Message) -> None:
    try:
        items = await cek.fetch_latest()
    except cek.CekError:
        await message.answer("Не вдалося отримати дані з @cek_info. Спробуйте пізніше.")
        return
    await message.answer(cek.format_reply(items), disable_web_page_preview=True)


@router.message(Command("subscribe"))
async def subscribe(message: Message, state: State) -> None:
    if state.subscribe(message.chat.id):
        await message.answer("Підписку увімкнено. Напишу, коли з'явиться новий графік для черги 5.2.")
    else:
        await message.answer("Ви вже підписані.")


@router.message(Command("unsubscribe"))
async def unsubscribe(message: Message, state: State) -> None:
    if state.unsubscribe(message.chat.id):
        await message.answer("Підписку вимкнено.")
    else:
        await message.answer("Ви не були підписані.")


@router.message(lambda m: m.text and not m.text.startswith("/"))
async def echo(message: Message) -> None:
    await message.answer(message.text)
