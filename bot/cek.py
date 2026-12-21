import html
import re
from dataclasses import dataclass
from datetime import datetime
from zoneinfo import ZoneInfo

import aiohttp

CHANNEL_URL = "https://t.me/s/cek_info"
USER_AGENT = "Mozilla/5.0 (compatible; telegram-bot-light/1.0)"
MAX_PAGES = 3
KYIV = ZoneInfo("Europe/Kyiv")

QUEUE_RE = re.compile(r"(?<![\d.])5\.2(?!\d)")
CITY_RE = re.compile(r"\bм\.\s*([A-Za-zА-ЯІЇЄҐа-яіїєґ'’-]+(?:\s+[А-ЯІЇЄҐ]{2,})?)")
DNIPRO_RE = re.compile(r"м\.\s*Дніпро(?!вськ)", re.IGNORECASE)
PREV_RE = re.compile(r'<link rel="prev" href="([^"]+)"')


@dataclass
class Post:
    id: int
    date: datetime
    text: str


class CekError(Exception):
    pass


def parse_posts(page: str) -> list[Post]:
    posts = []
    for chunk in page.split("tgme_widget_message_wrap")[1:]:
        pid = re.search(r'data-post="[^"/]+/(\d+)"', chunk)
        date = re.search(r'<time datetime="([^"]+)"', chunk)
        body = re.search(r'tgme_widget_message_text[^>]*>(.*?)</div>', chunk, re.S)
        if not (pid and date and body):
            continue
        raw = re.sub(r"<br\s*/?>", "\n", body.group(1))
        text = html.unescape(re.sub(r"<[^>]+>", "", raw)).replace("\xa0", " ").strip()
        posts.append(Post(int(pid.group(1)), datetime.fromisoformat(date.group(1)).astimezone(KYIV), text))
    return posts


def prev_page_url(page: str) -> str | None:
    m = PREV_RE.search(page)
    return "https://t.me" + html.unescape(m.group(1)) if m else None


def is_dnipro_notice(text: str) -> bool:
    return bool(DNIPRO_RE.search(text))


EMERGENCY_RE = re.compile(
    r"аварійн\w*\s+відключ|екстрен\w*\s+(?:аварійн|відключ)"
    r"|графіки\s+погодинних\s+відключень\s+не\s+діють|припинилася\s+подача\s+електроенергії",
    re.IGNORECASE,
)


def is_emergency(post: Post) -> bool:
    return is_dnipro_notice(post.text) and bool(EMERGENCY_RE.search(post.text))


EMERGENCY_ON_TEXT = "📢 УВАГА ⚠️ ЗАСТОСОВАНІ ЕКСТРЕНІ АВАРІЙНІ ВІДКЛЮЧЕННЯ ❌"
EMERGENCY_OFF_TEXT = "📢 УВАГА ⚠️ ЕКСТРЕНІ АВАРІЙНІ ВІДКЛЮЧЕННЯ СКАСОВАНО ❎"
_KIND_WORDS_RE = re.compile(r"екстрен|аварійн")


def emergency_kind(post: Post) -> str | None:
    low = post.text.lower()
    words = bool(_KIND_WORDS_RE.search(low))
    cancelled = "скасов" in low and words
    off = cancelled or "повертаємося до графіків" in low
    on = ("застосову" in low and words) or "графіки погодинних відключень не діють" in low
    if off and on:
        return "off" if "скасов" in low else "on"
    if off:
        return "off"
    return "on" if on else None


def format_emergency_short(post: Post) -> str | None:
    kind = emergency_kind(post)
    return {"on": EMERGENCY_ON_TEXT, "off": EMERGENCY_OFF_TEXT}.get(kind)


def find_emergency(posts: list[Post]) -> Post | None:
    return max((p for p in posts if is_emergency(p)), key=lambda p: p.id, default=None)


def mentions_other_city(text: str) -> bool:
    return any(not c.upper().startswith("ДНІПРО") for c in CITY_RE.findall(text))


def queue_block(text: str) -> str | None:
    lines = text.split("\n")
    for i, line in enumerate(lines):
        if "черг" in line.lower() and QUEUE_RE.search(line):
            end = i + 1
            while end < len(lines) and lines[end].strip():
                end += 1
            return "\n".join(lines[i:end])
    return None


def queue_section(text: str) -> str | None:
    block = queue_block(text)
    if block is None:
        return None
    head = re.split(r"\n[🔹📌]", text, maxsplit=1)[0].strip()
    return block if head == block or text.startswith(block) else f"{head}\n\n{block}"


def find_queue_post(posts: list[Post]) -> tuple[Post, str] | None:
    for post in sorted(posts, key=lambda p: p.id, reverse=True):
        if mentions_other_city(post.text):
            continue
        section = queue_section(post.text)
        if section:
            return post, section
    return None


def find_dnipro_notice(posts: list[Post]) -> Post | None:
    for post in sorted(posts, key=lambda p: p.id, reverse=True):
        if is_dnipro_notice(post.text):
            return post
    return None


def select(posts: list[Post]) -> list[tuple[Post, str]]:
    result = []
    schedule = find_queue_post(posts)
    notice = find_dnipro_notice(posts)
    if notice and (not schedule or notice.id > schedule[0].id):
        result.append((notice, notice.text))
    if schedule:
        result.append(schedule)
    return result


async def fetch_page(session: aiohttp.ClientSession, url: str) -> str:
    async with session.get(url) as resp:
        resp.raise_for_status()
        return await resp.text()


async def fetch_posts(need_notice: bool = True, need_emergency: bool = False) -> list[Post]:
    timeout = aiohttp.ClientTimeout(total=15)
    posts: list[Post] = []
    try:
        async with aiohttp.ClientSession(timeout=timeout, headers={"User-Agent": USER_AGENT}) as session:
            url: str | None = CHANNEL_URL
            for _ in range(MAX_PAGES):
                if not url:
                    break
                page = await fetch_page(session, url)
                posts += parse_posts(page)
                if (
                    find_queue_post(posts)
                    and (not need_notice or find_dnipro_notice(posts))
                    and (not need_emergency or find_emergency(posts))
                ):
                    break
                url = prev_page_url(page)
    except (aiohttp.ClientError, TimeoutError) as e:
        raise CekError(str(e)) from e
    return posts


async def fetch_latest() -> list[tuple[Post, str]]:
    return select(await fetch_posts())


async def fetch_cycle_posts() -> list[Post]:
    return await fetch_posts(need_notice=False, need_emergency=True)


async def fetch_schedule() -> tuple[Post, str] | None:
    return find_queue_post(await fetch_posts(need_notice=False))


DATE_RE = re.compile(
    r"(?<!\d)(\d{1,2})\s+(СІЧНЯ|ЛЮТОГО|БЕРЕЗНЯ|КВІТНЯ|ТРАВНЯ|ЧЕРВНЯ|ЛИПНЯ|СЕРПНЯ|ВЕРЕСНЯ|ЖОВТНЯ|ЛИСТОПАДА|ГРУДНЯ)(?!\w)",
    re.IGNORECASE,
)
TIME_RE = re.compile(r"\d{1,2}:\d{2}\s*[-–—]\s*\d{1,2}:\d{2}")
NOTE = "\n\n(текст скорочено)"


def target_date(text: str) -> str | None:
    intro = re.split(r"\n[🔹📌]", text, maxsplit=1)[0]
    m = DATE_RE.search(intro)
    return f"{m.group(1)} {m.group(2).upper()}" if m else None


def format_schedule(post: Post, limit: int = 4096) -> str | None:
    block = queue_block(post.text)
    if block is None:
        return None
    times = TIME_RE.findall(block) or [ln.strip() for ln in block.split("\n")[1:] if ln.strip()]
    link = f"https://t.me/cek_info/{post.id}"
    top = f"<b>ЧЕРГА 5.2</b>\n({post.date:%d.%m.%Y %H:%M})\n\n"
    day = target_date(post.text)
    if day:
        top += f"🔹 {html.escape(day)}:\n\n"
    tail = f"\n\n{link}"
    body = "\n".join(html.escape(t) for t in times)
    if len(top) + len(body) + len(tail) > limit:
        room = limit - len(top) - len(tail) - len(NOTE)
        body = body[: max(room, 0)].rsplit("\n", 1)[0] + NOTE
    return top + body + tail


def format_notice(post: Post, text: str, limit: int) -> str:
    link = f"https://t.me/cek_info/{post.id}"
    head = f"{post.date:%d.%m.%Y %H:%M}\n"
    while True:
        part = f"{head}{html.escape(text)}\n{link}"
        if len(part) <= limit or not text:
            return part
        text = text[: int(len(text) * 0.9) - len(NOTE)].rstrip() + NOTE


def format_emergency(post: Post, limit: int = 4096) -> str:
    head = f"<b>⚠️ АВАРІЙНІ ВІДКЛЮЧЕННЯ (Дніпро)</b>\n({post.date:%d.%m.%Y %H:%M})\n\n"
    tail = f"\n\nhttps://t.me/cek_info/{post.id}"
    text = post.text
    while True:
        msg = head + html.escape(text) + tail
        if len(msg) <= limit or not text:
            return msg
        text = text[: int(len(text) * 0.9) - len(NOTE)].rstrip() + NOTE


def format_reply(items: list[tuple[Post, str]], limit: int = 4096) -> str:
    if not items:
        return "Нічого не знайдено про відключення для Дніпра, черга 5.2."
    sep = "\n\n---\n\n"
    parts: list[str] = []
    for post, text in items:
        schedule = None if is_dnipro_notice(post.text) else format_schedule(post, limit)
        remaining = limit - len(sep) * (len(items) - 1)
        parts.append(schedule or format_notice(post, text, remaining // len(items)))
    return sep.join(parts)
