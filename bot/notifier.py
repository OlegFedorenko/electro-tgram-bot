import asyncio
import logging
from collections.abc import Awaitable, Callable

from bot import cek
from bot.state import State

log = logging.getLogger(__name__)

Fetch = Callable[[], Awaitable[tuple[cek.Post, str] | None]]
FetchEmergency = Callable[[], Awaitable[cek.Post | None]]
FetchPosts = Callable[[], Awaitable[list[cek.Post]]]
Send = Callable[[int, str], Awaitable[None]]


class ChatGone(Exception):
    pass


def is_new(last_post_id: int | None, post_id: int) -> bool:
    return last_post_id is not None and post_id > last_post_id


def build_message(post: cek.Post, section: str) -> str:
    return cek.format_schedule(post) or cek.format_reply([(post, section)])


async def broadcast(state: State, text: str, send: Send) -> int:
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
    return sent


async def check_emergency_once(state: State, fetch: FetchEmergency, send: Send) -> int:
    try:
        post = await fetch()
    except cek.CekError as e:
        log.warning("Не вдалося перевірити аварійні повідомлення: %s", e)
        return 0
    if post is None:
        if state.last_emergency_post_id is None:
            state.last_emergency_post_id = 0
            state.save()
        return 0
    if state.last_emergency_post_id is None:
        state.last_emergency_post_id = post.id
        state.save()
        return 0
    if not is_new(state.last_emergency_post_id, post.id):
        return 0
    sent = await broadcast(state, cek.format_emergency_short(post) or cek.format_emergency(post), send)
    state.last_emergency_post_id = post.id
    state.save()
    return sent


async def check_cycle(state: State, fetch: FetchPosts, send: Send) -> None:
    try:
        posts = await fetch()
    except cek.CekError as e:
        log.warning("Не вдалося перевірити канал: %s", e)
        return

    async def schedule():
        return cek.find_queue_post(posts)

    async def emergency():
        return cek.find_emergency(posts)

    for check, fetch_one in ((check_once, schedule), (check_emergency_once, emergency)):
        try:
            await check(state, fetch_one, send)
        except Exception:
            log.exception("Помилка перевірки")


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
    sent = await broadcast(state, build_message(post, section), send)
    state.last_post_id = post.id
    state.save()
    return sent


async def run_loop(state: State, fetch: FetchPosts, send: Send, interval: float) -> None:
    while True:
        try:
            await check_cycle(state, fetch, send)
        except asyncio.CancelledError:
            raise
        except Exception:
            log.exception("Помилка у фоновій перевірці")
        await asyncio.sleep(interval)
