from aiogram.types import BotCommand

COMMANDS = [
    BotCommand(command="start", description="Привітання"),
    BotCommand(command="help", description="Список команд"),
    BotCommand(command="light", description="Останній графік для черги 5.2"),
    BotCommand(command="subscribe", description="Сповіщати про новий графік"),
    BotCommand(command="unsubscribe", description="Вимкнути сповіщення"),
]
