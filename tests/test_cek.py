from pathlib import Path

from bot import cek

PAGE = (Path(__file__).parent / "fixtures" / "cek_info.html").read_text(encoding="utf-8")
POSTS = cek.parse_posts(PAGE)


def test_parse_posts():
    ids = [p.id for p in POSTS]
    assert 4631 in ids and 4629 in ids
    p = next(p for p in POSTS if p.id == 4631)
    assert "Черга 5.2" in p.text and p.date.tzinfo is not None


def test_prev_page_url():
    assert cek.prev_page_url(PAGE) == "https://t.me/s/cek_info?before=4623"


def test_queue_post_is_newest_schedule_with_5_2():
    post, section = cek.find_queue_post(POSTS)
    assert post.id == 4631
    assert "Черга 5.2" in section and "04:00-11:00" in section
    assert "Черга 5.1" not in section and "Черга 6.1" not in section
    assert "21 ГРУДНЯ" in section


def test_other_city_posts_skipped():
    other = cek.Post(9999, POSTS[0].date, "Шановні мешканці м. ПАВЛОГРАД\n📌 5.2 черга:\n✔️ 00:00 - 02:00")
    assert cek.find_queue_post([other]) is None


def test_dnipro_notice():
    notice = cek.find_dnipro_notice(POSTS)
    assert notice.id == 4625
    assert cek.is_dnipro_notice("Шановні споживачі м.Дніпро!")
    assert not cek.is_dnipro_notice("планові роботи у ДНІПРОВСЬКОМУ РАЙОНІ")


def test_select_puts_newer_notice_first():
    items = cek.select(POSTS)
    assert [p.id for p, _ in items] == sorted((p.id for p, _ in items), reverse=True)


def test_nothing_found():
    assert "Нічого не знайдено" in cek.format_reply([])
    assert cek.select([]) == []


def test_truncation():
    p = cek.Post(1, POSTS[0].date, "x" * 10000)
    assert len(cek.format_reply([(p, p.text)])) <= 4096


EXPECTED_4631 = """<b>ЧЕРГА 5.2</b>
(20.12.2026 20:10)

🔹 21 ГРУДНЯ:

00:00-00:30
04:00-11:00
14:30-21:30

https://t.me/cek_info/4631"""


def _post(text, pid=1):
    return cek.Post(pid, POSTS[0].date, text)


def test_schedule_format_exact():
    post = next(p for p in POSTS if p.id == 4631)
    assert cek.format_schedule(post) == EXPECTED_4631
    assert cek.format_reply(cek.select([post])) == EXPECTED_4631


def test_schedule_missing_date_omits_line():
    msg = cek.format_schedule(_post("Повідомляємо про відключення:\n🔹 Черга 5.2\n00:00-04:00\n08:00-12:00"))
    assert "🔹 " not in msg.split("\n\n")[1] and "00:00-04:00\n08:00-12:00" in msg
    assert msg.startswith("<b>ЧЕРГА 5.2</b>\n(")


def test_schedule_uses_first_date_only():
    msg = cek.format_schedule(_post("На 21 грудня та 22 грудня:\n🔹 Черга 5.2\n00:00-04:00"))
    assert "🔹 21 ГРУДНЯ:" in msg and "22" not in msg


def test_html_escaping():
    p = _post("Увага <b>&\n🔹 Черга 5.2\n<i>00:00</i>\nx<y>")
    msg = cek.format_schedule(p)
    assert "<i>" not in msg and "&lt;i&gt;00:00&lt;/i&gt;" in msg
    notice = _post("Шановні споживачі м. Дніпро <script>&", 5)
    out = cek.format_reply([(notice, notice.text)])
    assert "&lt;script&gt;&amp;" in out and "<script>" not in out


def test_notice_part_keeps_format_and_separator():
    notice = next(p for p in POSTS if p.id == 4625)
    schedule = next(p for p in POSTS if p.id == 4631)
    out = cek.format_reply([(notice, notice.text), (schedule, "")])
    first, second = out.split("\n\n---\n\n")
    assert first.startswith("19.12.2026 00:59\n") and first.endswith("https://t.me/cek_info/4625")
    assert second == EXPECTED_4631


def test_schedule_truncation():
    p = _post("21 ГРУДНЯ\n🔹 Черга 5.2\n" + "\n".join(f"{i % 24:02d}:00-{i % 24:02d}:30" for i in range(2000)))
    msg = cek.format_schedule(p)
    assert len(msg) <= 4096 and "(текст скорочено)" in msg and msg.endswith("https://t.me/cek_info/1")
