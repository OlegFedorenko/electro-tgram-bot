# Автозапуск бота на macOS (launchd)

Бот запускається сам після входу в систему і перезапускається, якщо впаде. Права адміністратора не потрібні.

## Встановлення

1. Зупиніть бота, який запущено вручну: натисніть `Ctrl+C` у його терміналі. Два екземпляри з одним токеном дають помилку `TelegramConflictError`.

2. Переконайтеся, що жодного екземпляра не залишилось. Команда має нічого не вивести:

```bash
pgrep -fl "bot.main"
```

3. Створіть папку для логів:

```bash
mkdir -p /Users/olegfedorenko/telegram-bot/logs
```

4. Скопіюйте plist у LaunchAgents:

```bash
cp /Users/olegfedorenko/telegram-bot/deploy/com.user.telegram-bot.plist ~/Library/LaunchAgents/
```

5. Увімкніть автозапуск (бот стартує одразу):

```bash
launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/com.user.telegram-bot.plist
```

6. Перевірте стан. У виводі має бути `state = running`:

```bash
launchctl print gui/$(id -u)/com.user.telegram-bot
```

7. Подивіться лог:

```bash
tail -n 30 /Users/olegfedorenko/telegram-bot/logs/bot.log
```

Помилки пишуться в `logs/bot.err.log`.

## Перезапуск (наприклад, після оновлення коду)

```bash
launchctl kickstart -k gui/$(id -u)/com.user.telegram-bot
```

## Зупинка і видалення

1. Вимкніть автозапуск:

```bash
launchctl bootout gui/$(id -u)/com.user.telegram-bot
```

2. Видаліть plist:

```bash
rm ~/Library/LaunchAgents/com.user.telegram-bot.plist
```

## Коли бот працює

Бот працює, лише поки Mac увімкнений і не спить: коли Mac засинає, сповіщення не надходять. Щоб Mac не засинав на живленні від мережі, відкрийте Системні налаштування, розділ "Батарея" (або "Енергія"), і вимкніть автоматичний сон для живлення від адаптера. Те саме робить команда `sudo pmset -c sleep 0`, але вона потребує пароля адміністратора і міняє системне налаштування, тож краще скористайтеся графічними налаштуваннями.

Якщо закрити кришку ноутбука без зовнішнього монітора, Mac усе одно засне. Для надійної роботи вночі краще окремий сервер.
