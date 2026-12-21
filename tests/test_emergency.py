import asyncio
import json
from datetime import datetime
from pathlib import Path

from bot import cek, notifier
from bot.state import State

PAGE = (Path(__file__).parent / "fixtures" / "cek_info.html").read_text(encoding="utf-8")
POSTS = cek.parse_posts(PAGE)
D = datetime.fromisoformat("2026-12-19T12:22:00+02:00")

EMERGENCY_TXT = 'Шановні споживачі  м.Дніпро‼️ \n\nЗа командою диспетчерського центру НЕК "Укренерго" застосовуються ЕКСТРЕНІ АВАРІЙНІ ВІДКЛЮЧЕННЯ‼️ \n\nГРАФІКИ ПОГОДИННИХ ВІДКЛЮЧЕНЬ не діють‼️'
CANCEL_TXT = 'Шановні споживачі  м.Дніпро! \n\nПовідомляємо, що за командою диспетчерського центру НЕК "Укренерго" скасовуються ЕКСТРЕНІ АВАРІЙНІ ВІДКЛЮЧЕННЯ‼️ \n\nПовертаємося до ГРАФІКІВ ПОГОДИННИХ ВІДКЛЮЧЕНЬ‼️'
PLANNED = "Шановні споживачі! Повідомляємо про планові роботи у м. ДНІПРО на 14 ГРУДНЯ з 09:00 до 17:00 за адресами:\nвул. Аеродром: 14"
DISTRICT = "Повідомляємо про планові роботи у ДНІПРОВСЬКОМУ РАЙОНІ на 14 ГРУДНЯ"
PAVLOGRAD = "Шановні споживачі  м.Павлоград‼️ \n\nЗа командою ... застосовуються ЕКСТРЕНІ АВАРІЙНІ ВІДКЛЮЧЕННЯ‼️"
COMPENSATION = "Шановні споживачі м. ДНІПРО та Дніпропетровській області ‼️\n\nвнаслідок масштабних аварій чи неконтрольованих масованих відключень енергообладнання"
OUTAGE = 'Шановні споживачі м. ДНІПРО‼️ \n\nПрипинилася подача електроенергії на енергообладнання ПрАТ "ПЕЕМ "ЦЕК"'


def post(text, pid=1):
    return cek.Post(pid, D, text)


def run(c):
    return asyncio.run(c)


def test_is_emergency_on_fixture_and_samples():
    assert cek.is_emergency(next(p for p in POSTS if p.id == 4625))
    assert not any(cek.is_emergency(p) for p in POSTS if p.id != 4625)
    assert cek.is_emergency(post(EMERGENCY_TXT)) and cek.is_emergency(post(CANCEL_TXT))
    assert cek.is_emergency(post(OUTAGE))
    for txt in (PLANNED, DISTRICT, PAVLOGRAD, COMPENSATION):
        assert not cek.is_emergency(post(txt))


def test_find_emergency_newest():
    assert cek.find_emergency(POSTS).id == 4625
    assert cek.find_emergency([post(PLANNED)]) is None


def test_format_emergency():
    p = next(p for p in POSTS if p.id == 4625)
    msg = cek.format_emergency(p)
    assert msg.startswith("<b>⚠️ АВАРІЙНІ ВІДКЛЮЧЕННЯ (Дніпро)</b>\n(19.12.2026 00:59)\n\n")
    assert "ЕКСТРЕНІ АВАРІЙНІ ВІДКЛЮЧЕННЯ" in msg and msg.endswith("\n\nhttps://t.me/cek_info/4625")


def test_format_emergency_escape_and_truncate():
    msg = cek.format_emergency(post("м. Дніпро <b>&аварійні відключення"))
    assert "&lt;b&gt;&amp;" in msg
    long = cek.format_emergency(post("м. Дніпро аварійні відключення " + "я" * 10000, 7))
    assert len(long) <= 4096 and "(текст скорочено)" in long and long.endswith("https://t.me/cek_info/7")


def test_state_backward_compatible(tmp_path):
    p = tmp_path / "s.json"
    p.write_text(json.dumps({"subscribers": [5], "last_post_id": 3}))
    s = State(p)
    assert s.subscribers == {5} and s.last_post_id == 3 and s.last_emergency_post_id is None
    s.last_emergency_post_id = 9
    s.save()
    assert State(p).last_emergency_post_id == 9 and State(p).last_post_id == 3


class Sender:
    def __init__(self, gone=(), fail=()):
        self.calls, self.gone, self.fail = [], set(gone), set(fail)

    async def __call__(self, chat_id, text):
        if chat_id in self.gone:
            raise notifier.ChatGone()
        if chat_id in self.fail:
            raise RuntimeError("x")
        self.calls.append((chat_id, text))


def fetch_of(result):
    async def f():
        if isinstance(result, Exception):
            raise result
        return result

    return f


def test_first_run_silent_then_new_post_sent_once(tmp_path):
    path = tmp_path / "s.json"
    s = State(path)
    s.subscribe(1)
    sender = Sender()
    old, new = post(EMERGENCY_TXT, 10), post(CANCEL_TXT, 11)
    assert run(notifier.check_emergency_once(s, fetch_of(old), sender)) == 0
    assert sender.calls == [] and State(path).last_emergency_post_id == 10
    assert run(notifier.check_emergency_once(s, fetch_of(new), sender)) == 1
    assert sender.calls[0][1] == cek.EMERGENCY_OFF_TEXT
    s2 = State(path)
    assert run(notifier.check_emergency_once(s2, fetch_of(new), sender)) == 0
    assert len(sender.calls) == 1


def test_fetch_error_does_not_advance_and_blocked_chat_skipped(tmp_path):
    s = State(tmp_path / "s.json")
    for c in (1, 2, 3):
        s.subscribe(c)
    s.last_emergency_post_id = 10
    sender = Sender(gone={1}, fail={2})
    assert run(notifier.check_emergency_once(s, fetch_of(cek.CekError("x")), sender)) == 0
    assert s.last_emergency_post_id == 10
    assert run(notifier.check_emergency_once(s, fetch_of(post(CANCEL_TXT, 11)), sender)) == 1
    assert [c for c, _ in sender.calls] == [3]
    assert State(tmp_path / "s.json").subscribers == {2, 3} and s.last_emergency_post_id == 11


def test_cycle_one_fetch_serves_both_and_failure_isolated(tmp_path):
    s = State(tmp_path / "s.json")
    s.subscribe(1)
    s.last_post_id = 4630
    s.last_emergency_post_id = 4600
    sender = Sender()
    fetches = []

    async def fetch():
        fetches.append(1)
        return POSTS

    run(notifier.check_cycle(s, fetch, sender))
    assert len(fetches) == 1 and len(sender.calls) == 2
    assert s.last_post_id == 4631 and s.last_emergency_post_id == 4625

    s.last_post_id, s.last_emergency_post_id = 4630, 4600
    sender2 = Sender()
    orig = cek.find_queue_post
    cek.find_queue_post = lambda posts: (_ for _ in ()).throw(ValueError("boom"))
    try:
        run(notifier.check_cycle(s, fetch, sender2))
    finally:
        cek.find_queue_post = orig
    assert len(sender2.calls) == 1 and "ЕКСТРЕНІ" in sender2.calls[0][1]
    assert s.last_emergency_post_id == 4625 and s.last_post_id == 4630

    run(notifier.check_cycle(s, fetch_of(cek.CekError("net")), Sender()))


ON_QUOTE = '📢 Шановні споживачі м.Дніпро‼️ За командою диспетчерського центру НЕК "Укренерго" застосовуються ЕКСТРЕНІ АВАРІЙНІ ВІДКЛЮЧЕННЯ‼️ ГРАФІКИ ПОГОДИННИХ ВІДКЛЮЧЕНЬ не діють‼️'
OFF_QUOTE = '📢 Шановні споживачі м.Дніпро! Повідомляємо, що за командою диспетчерського центру НЕК "Укренерго" скасовуються ЕКСТРЕНІ АВАРІЙНІ ВІДКЛЮЧЕННЯ‼️ Повертаємося до ГРАФІКІВ ПОГОДИННИХ ВІДКЛЮЧЕНЬ‼️'


def test_kind_and_exact_strings():
    assert cek.emergency_kind(post(ON_QUOTE)) == "on"
    assert cek.emergency_kind(post(OFF_QUOTE)) == "off"
    assert cek.format_emergency_short(post(ON_QUOTE)) == "📢 УВАГА ⚠️ ЗАСТОСОВАНІ ЕКСТРЕНІ АВАРІЙНІ ВІДКЛЮЧЕННЯ ❌"
    assert cek.format_emergency_short(post(OFF_QUOTE)) == "📢 УВАГА ⚠️ ЕКСТРЕНІ АВАРІЙНІ ВІДКЛЮЧЕННЯ СКАСОВАНО ❎"
    assert cek.emergency_kind(next(p for p in POSTS if p.id == 4625)) == "on"
    assert cek.emergency_kind(post(EMERGENCY_TXT)) == "on" and cek.emergency_kind(post(CANCEL_TXT)) == "off"


def test_kind_edge_cases():
    assert cek.emergency_kind(post(OUTAGE)) is None and cek.format_emergency_short(post(OUTAGE)) is None
    assert cek.emergency_kind(post("м.Дніпро")) is None
    mixed_off = "м.Дніпро скасовуються екстрені відключення, графіки погодинних відключень не діють"
    assert cek.emergency_kind(post(mixed_off)) == "off"
    mixed_on = "м.Дніпро застосовуються аварійні відключення. Повертаємося до графіків завтра"
    assert cek.emergency_kind(post(mixed_on)) == "on"
    assert cek.emergency_kind(post("Повертаємося до графіків погодинних відключень")) == "off"


def test_notifier_sends_short_and_falls_back_to_full(tmp_path):
    s = State(tmp_path / "s.json")
    s.subscribe(1)
    s.last_emergency_post_id = 1
    sender = Sender()
    run(notifier.check_emergency_once(s, fetch_of(post(ON_QUOTE, 2)), sender))
    run(notifier.check_emergency_once(s, fetch_of(post(OUTAGE, 3)), sender))
    assert sender.calls[0][1] == cek.EMERGENCY_ON_TEXT
    assert sender.calls[1][1].startswith("<b>⚠️ АВАРІЙНІ ВІДКЛЮЧЕННЯ (Дніпро)</b>") and "Припинилася" in sender.calls[1][1]
