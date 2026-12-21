import asyncio
import json
from pathlib import Path

import pytest

from bot import cek, notifier
from bot.state import State

PAGE = (Path(__file__).parent / "fixtures" / "cek_info.html").read_text(encoding="utf-8")
SCHEDULE = cek.find_queue_post(cek.parse_posts(PAGE))


def make_fetch(result):
    async def fetch():
        if isinstance(result, Exception):
            raise result
        return result

    return fetch


class Sender:
    def __init__(self, gone=(), fail=()):
        self.calls, self.gone, self.fail = [], set(gone), set(fail)

    async def __call__(self, chat_id, text):
        if chat_id in self.gone:
            raise notifier.ChatGone()
        if chat_id in self.fail:
            raise RuntimeError("boom")
        self.calls.append((chat_id, text))


def run(coro):
    return asyncio.run(coro)


def test_is_new():
    assert not notifier.is_new(None, 5)
    assert notifier.is_new(4, 5)
    assert not notifier.is_new(5, 5)
    assert not notifier.is_new(6, 5)


def test_build_message():
    msg = notifier.build_message(*SCHEDULE)
    assert msg.startswith("Новий графік для черги 5.2")
    assert "Черга 5.2" in msg and "https://t.me/cek_info/4631" in msg and "20.12.2026" in msg
    assert len(msg) <= 4096


def test_state_roundtrip_and_idempotence(tmp_path):
    path = tmp_path / "data" / "state.json"
    s = State(path)
    assert s.subscribe(1) and not s.subscribe(1)
    s.last_post_id = 7
    s.save()
    assert json.loads(path.read_text())["subscribers"] == [1]
    assert not list(path.parent.glob("*.tmp"))
    s2 = State(path)
    assert s2.subscribers == {1} and s2.last_post_id == 7
    assert s2.unsubscribe(1) and not s2.unsubscribe(1)
    assert State(path).subscribers == set()


def test_first_run_records_and_sends_nothing(tmp_path):
    s = State(tmp_path / "s.json")
    s.subscribe(1)
    sender = Sender()
    assert run(notifier.check_once(s, make_fetch(SCHEDULE), sender)) == 0
    assert sender.calls == [] and State(tmp_path / "s.json").last_post_id == 4631


def test_new_post_sent_once_even_after_restart(tmp_path):
    p = tmp_path / "s.json"
    s = State(p)
    s.subscribe(1)
    s.subscribe(2)
    s.last_post_id = 4630
    s.save()
    sender = Sender()
    assert run(notifier.check_once(s, make_fetch(SCHEDULE), sender)) == 2
    assert [c for c, _ in sender.calls] == [1, 2]
    s = State(p)
    assert run(notifier.check_once(s, make_fetch(SCHEDULE), sender)) == 0
    assert len(sender.calls) == 2


def test_fetch_error_does_not_advance(tmp_path):
    s = State(tmp_path / "s.json")
    s.last_post_id = 4630
    s.subscribe(1)
    sender = Sender()
    assert run(notifier.check_once(s, make_fetch(cek.CekError("x")), sender)) == 0
    assert s.last_post_id == 4630
    assert run(notifier.check_once(s, make_fetch(SCHEDULE), sender)) == 1


def test_failed_chats_do_not_stop_others(tmp_path):
    s = State(tmp_path / "s.json")
    for c in (1, 2, 3):
        s.subscribe(c)
    s.last_post_id = 4630
    sender = Sender(gone={1}, fail={2})
    assert run(notifier.check_once(s, make_fetch(SCHEDULE), sender)) == 1
    assert [c for c, _ in sender.calls] == [3]
    assert State(tmp_path / "s.json").subscribers == {2, 3}
    assert s.last_post_id == 4631


def test_no_schedule_found_first_run(tmp_path):
    s = State(tmp_path / "s.json")
    assert run(notifier.check_once(s, make_fetch(None), Sender())) == 0
    assert s.last_post_id == 0


def test_loop_survives_errors_and_cancels():
    calls = []

    async def fetch():
        calls.append(1)
        raise ValueError("unexpected")

    async def main():
        t = asyncio.create_task(notifier.run_loop(State(Path("/nonexistent-x/s.json")), fetch, Sender(), 0.01))
        await asyncio.sleep(0.05)
        t.cancel()
        with pytest.raises(asyncio.CancelledError):
            await t

    run(main())
    assert len(calls) >= 2
