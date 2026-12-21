import asyncio
from types import SimpleNamespace

from aiogram.filters import Command
from aiogram.types import ReplyKeyboardMarkup, ReplyKeyboardRemove

from bot import commands, handlers
from bot.state import State


class FakeMessage:
    def __init__(self, text="", chat_id=1):
        self.text, self.chat = text, SimpleNamespace(id=chat_id)
        self.from_user = SimpleNamespace(first_name="Олег")
        self.answers = []

    async def answer(self, text, **kw):
        self.answers.append((text, kw))


def run(c):
    return asyncio.run(c)


def test_commands_list_unchanged():
    assert [(c.command, c.description) for c in commands.COMMANDS] == [
        ("start", "Привітання"),
        ("help", "Список команд"),
        ("light", "Останній графік для черги 5.2"),
        ("subscribe", "Сповіщати про новий графік"),
        ("unsubscribe", "Вимкнути сповіщення"),
    ]


def test_handlers_have_only_command_filters():
    for fn in (handlers.light, handlers.subscribe, handlers.unsubscribe, handlers.help_):
        hs = [h for h in handlers.router.message.handlers if h.callback is fn]
        assert len(hs) == 1
        assert all(isinstance(f.callback, Command) for f in hs[0].filters)


def test_hint_ignores_commands():
    h = next(h for h in handlers.router.message.handlers if h.callback is handlers.hint)
    cond = h.filters[0].callback
    assert not cond(SimpleNamespace(text="/unknown")) and cond(SimpleNamespace(text="⚡ Графік 5.2"))


def test_no_reply_has_keyboard_markup(tmp_path, monkeypatch):
    async def fake_fetch():
        return []

    monkeypatch.setattr(handlers.cek, "fetch_latest", fake_fetch)
    st = State(tmp_path / "s.json")
    m = FakeMessage()
    for coro in (handlers.start(m), handlers.help_(m), handlers.light(m), handlers.subscribe(m, st),
                 handlers.subscribe(m, st), handlers.unsubscribe(m, st), handlers.unsubscribe(m, st),
                 handlers.hint(m)):
        run(coro)
    assert len(m.answers) == 9
    assert not any(isinstance(kw.get("reply_markup"), ReplyKeyboardMarkup) for _, kw in m.answers)


def test_start_greeting_removes_old_keyboard(monkeypatch):
    async def fake_fetch():
        return []

    monkeypatch.setattr(handlers.cek, "fetch_latest", fake_fetch)
    m = FakeMessage()
    run(handlers.start(m))
    assert isinstance(m.answers[0][1]["reply_markup"], ReplyKeyboardRemove)
    assert "меню" in m.answers[0][0] and "кнопк" not in m.answers[0][0].lower()


def test_hint_removes_old_keyboard():
    m = FakeMessage("🔔 Підписатися")
    run(handlers.hint(m))
    assert isinstance(m.answers[0][1]["reply_markup"], ReplyKeyboardRemove)
    assert "/help" in m.answers[0][0]


def test_start_sends_greeting_then_light(monkeypatch):
    async def fake_fetch():
        return []

    monkeypatch.setattr(handlers.cek, "fetch_latest", fake_fetch)
    start_msg, light_msg = FakeMessage(), FakeMessage()
    run(handlers.start(start_msg))
    run(handlers.light(light_msg))
    assert len(start_msg.answers) == 2 and len(light_msg.answers) == 1
    assert start_msg.answers[1][0] == light_msg.answers[0][0]
