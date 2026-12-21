import asyncio
import logging
from collections.abc import Awaitable, Callable

from bot import cek
from bot.state import State

log = logging.getLogger(__name__)

PREFIX = "Новий графік для черги 5.2\n\n"

Fetch = Callable[[], Awaitable[tuple[cek.Post, str] | None]]
Send = Callable[[int, str], Awaitable[None]]


class ChatGone(Exception):
    pass


def is_new(last_post_id: int | None, post_id: int) -> bool:
    return last_post_id is not None and post_id > last_post_id


def build_message(post: cek.Post, section: str) -> str:
    return PREFIX + cek.format_reply([(post, section)], limit=4096 - len(PREFIX))


async def check_once(state: State, fetch: Fetch, send: Send) -> int:
    try:
        found = await fetch()
    except cek.CekError as e:
        log.warning("Не вдалося перевірити канал: %s", e)
        return 0
    if found is None:
        if state.last_post_id is None:
            state.last_post_id = 0
            state.save()
        return 0
    post, section = found
    if state.last_post_id is None:
        state.last_post_id = post.id
        state.save()
        return 0
    if not is_new(state.last_post_id, post.id):
        return 0
    text = build_message(post, section)
    sent = 0
    for chat_id in sorted(state.subscribers):
        try:
            await send(chat_id, text)
            sent += 1
        except ChatGone:
            log.warning("Чат %s недоступний, видаляю з підписників", chat_id)
            state.unsubscribe(chat_id)
        except Exception as e:
            log.warning("Не вдалося надіслати у чат %s: %s", chat_id, e)
    state.last_post_id = post.id
    state.save()
    return sent


async def run_loop(state: State, fetch: Fetch, send: Send, interval: float) -> None:
    while True:
        try:
            await check_once(state, fetch, send)
        except asyncio.CancelledError:
            raise
        except Exception:
            log.exception("Помилка у фоновій перевірці")
        await asyncio.sleep(interval)
