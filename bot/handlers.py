from aiogram import F, Router
from aiogram.filters import Command, CommandStart
from aiogram.types import Message

from bot import cek, keyboards
from bot.state import State

router = Router()


@router.message(CommandStart())
async def start(message: Message) -> None:
    name = message.from_user.first_name if message.from_user else "друже"
    await message.answer(
        f"Привіт, {name}! Кнопки внизу, /help покаже команди.",
        reply_markup=keyboards.main_keyboard(),
    )
    await send_light(message)


@router.message(Command("help"))
async def help_(message: Message) -> None:
    await message.answer(
        "/start - привітання\n/help - список команд\n/light - останнє повідомлення ЦЕК про відключення, Дніпро, черга 5.2\n/subscribe - сповіщати про новий графік для черги 5.2\n/unsubscribe - вимкнути сповіщення\nАбо скористайтеся кнопками внизу.",
        reply_markup=keyboards.main_keyboard(),
    )


async def send_light(message: Message) -> None:
    kb = keyboards.main_keyboard()
    try:
        items = await cek.fetch_latest()
    except cek.CekError:
        await message.answer("Не вдалося отримати дані з @cek_info. Спробуйте пізніше.", reply_markup=kb)
        return
    await message.answer(cek.format_reply(items), disable_web_page_preview=True, reply_markup=kb)


@router.message(Command("light"))
@router.message(F.text == keyboards.LIGHT)
async def light(message: Message) -> None:
    await send_light(message)


@router.message(Command("subscribe"))
@router.message(F.text == keyboards.SUBSCRIBE)
async def subscribe(message: Message, state: State) -> None:
    if state.subscribe(message.chat.id):
        await message.answer("Підписку увімкнено. Напишу, коли з'явиться новий графік для черги 5.2.", reply_markup=keyboards.main_keyboard())
    else:
        await message.answer("Ви вже підписані.", reply_markup=keyboards.main_keyboard())


@router.message(Command("unsubscribe"))
@router.message(F.text == keyboards.UNSUBSCRIBE)
async def unsubscribe(message: Message, state: State) -> None:
    if state.unsubscribe(message.chat.id):
        await message.answer("Підписку вимкнено.", reply_markup=keyboards.main_keyboard())
    else:
        await message.answer("Ви не були підписані.", reply_markup=keyboards.main_keyboard())


@router.message(lambda m: m.text and not m.text.startswith("/"))
async def hint(message: Message) -> None:
    await message.answer("Скористайтеся кнопками нижче.", reply_markup=keyboards.main_keyboard())
