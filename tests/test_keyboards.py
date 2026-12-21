import asyncio
from types import SimpleNamespace

from aiogram.filters import Command

from bot import handlers, keyboards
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


def test_keyboard_layout():
    kb = keyboards.main_keyboard()
    labels = [b.text for row in kb.keyboard for b in row]
    assert labels == ["⚡ Графік 5.2", "🔔 Підписатися", "🔕 Відписатися"]
    assert kb.resize_keyboard and kb.is_persistent


def test_commands_list():
    assert [c.command for c in keyboards.COMMANDS] == ["start", "help", "light", "subscribe", "unsubscribe"]
    assert all(c.description for c in keyboards.COMMANDS)


def _filters(fn):
    return [h for h in handlers.router.message.handlers if h.callback is fn]


def test_button_text_routes_to_handlers():
    for fn, label in [(handlers.light, keyboards.LIGHT), (handlers.subscribe, keyboards.SUBSCRIBE),
                      (handlers.unsubscribe, keyboards.UNSUBSCRIBE)]:
        hs = _filters(fn)
        assert len(hs) == 2
        assert any(isinstance(f.callback, Command) for h in hs for f in h.filters)
        magic = [f.callback for h in hs for f in h.filters if not isinstance(f.callback, Command)]
        assert len(magic) == 1
        assert magic[0](SimpleNamespace(text=label))
        assert not magic[0](SimpleNamespace(text="інше"))


def test_button_texts_not_caught_by_hint_before_handlers():
    order = [h.callback for h in handlers.router.message.handlers]
    assert order.index(handlers.hint) > max(order.index(handlers.light), order.index(handlers.subscribe),
                                           order.index(handlers.unsubscribe))
    cond = _filters(handlers.hint)[0].filters[0].callback
    assert not cond(SimpleNamespace(text="/unknown")) and cond(SimpleNamespace(text="привіт"))


def test_actions_attach_keyboard(tmp_path):
    st = State(tmp_path / "s.json")
    m = FakeMessage()
    run(handlers.subscribe(m, st))
    run(handlers.subscribe(m, st))
    run(handlers.unsubscribe(m, st))
    run(handlers.unsubscribe(m, st))
    run(handlers.start(m))
    run(handlers.help_(m))
    run(handlers.hint(m))
    assert all(kw.get("reply_markup") is not None for _, kw in m.answers)
    assert len(m.answers) == 7
    assert "Кнопки" in m.answers[4][0] and "Скористайтеся кнопками" in m.answers[6][0]
