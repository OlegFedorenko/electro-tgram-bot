from aiogram import Router
from aiogram.filters import Command, CommandStart
from aiogram.types import Message

router = Router()


@router.message(CommandStart())
async def start(message: Message) -> None:
    name = message.from_user.first_name if message.from_user else "друже"
    await message.answer(f"Привіт, {name}! Я ехо-бот. Напиши щось, і я повторю. /help покаже команди.")


@router.message(Command("help"))
async def help_(message: Message) -> None:
    await message.answer("/start - привітання\n/help - список команд\nБудь-який текст - повторю його")


@router.message(lambda m: m.text and not m.text.startswith("/"))
async def echo(message: Message) -> None:
    await message.answer(message.text)
