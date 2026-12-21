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
