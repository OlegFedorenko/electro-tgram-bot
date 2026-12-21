from aiogram.types import BotCommand, KeyboardButton, ReplyKeyboardMarkup

LIGHT = "⚡ Графік 5.2"
SUBSCRIBE = "🔔 Підписатися"
UNSUBSCRIBE = "🔕 Відписатися"

COMMANDS = [
    BotCommand(command="start", description="Привітання"),
    BotCommand(command="help", description="Список команд"),
    BotCommand(command="light", description="Останній графік для черги 5.2"),
    BotCommand(command="subscribe", description="Сповіщати про новий графік"),
    BotCommand(command="unsubscribe", description="Вимкнути сповіщення"),
]


def main_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text=LIGHT)], [KeyboardButton(text=SUBSCRIBE), KeyboardButton(text=UNSUBSCRIBE)]],
        resize_keyboard=True,
        is_persistent=True,
    )
