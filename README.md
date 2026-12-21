# Telegram-бот

Простий бот на Python, aiogram 3 та long polling.

## Отримання токена

1. Відкрийте в Telegram [@BotFather](https://t.me/BotFather).
2. Надішліть `/newbot`, вкажіть назву та username (має закінчуватися на `bot`).
3. Скопіюйте токен, який видасть BotFather. Нікому його не передавайте і не додавайте в git.

## Налаштування

```bash
cp .env.example .env
# відкрийте .env і вставте токен: BOT_TOKEN=ваш_токен

python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Потрібен Python 3.11 або новіший.

## Запуск

```bash
python -m bot.main
```

Зупинити бота: `Ctrl+C`.

## Команди

- `/start` - привітання
- `/help` - список команд
- `/light` - останній графік для черги 5.2
- `/subscribe`, `/unsubscribe` - увімкнути або вимкнути сповіщення про новий графік

Усі дії також доступні кнопками внизу чату: "⚡ Графік 5.2", "🔔 Підписатися", "🔕 Відписатися". Список команд видно в меню Telegram. На інший текст бот підказує користуватися кнопками.
