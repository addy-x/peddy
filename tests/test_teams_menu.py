"""Teams 이모티콘 메뉴 시험. 창을 띄우지 않고 임시 폴더의 설정만 쓴다."""
from __future__ import annotations

import json
import tempfile
from pathlib import Path

import pytest
from PIL import Image, ImageFont

from peddy.teams.book import FAVORITES, RECENT, Book
from peddy.teams.menu import FACES, H, HEAD, ROW, W, Menu, button

try:
    ImageFont.truetype("malgun.ttf", 12), ImageFont.truetype("malgunbd.ttf", 12)
except OSError:
    pytestmark = pytest.mark.skip("the menu is written in Malgun Gothic, which every Windows has")

PLAIN = ["Manto", "Bonk", "Coco", "Donut", "Inky", *(f"Pet{i}" for i in range(13))]
COATS = {"Inky": {"고등어": "Inky-mackerel", "치즈": "Inky-cheese"}}
INKYS = ["Inky", "Inky-mackerel", "Inky-cheese"]
NAMES = [*PLAIN[:4], *INKYS, *PLAIN[5:]]


class Desk:
    """캐릭터 18마리와 무늬 둘, Manto의 그림 15장."""

    def __init__(self, pet: str = "Manto", many: int = 15) -> None:
        self.room = tempfile.TemporaryDirectory()       # 다 쓰면 저절로 지워진다
        self.at = Path(self.room.name)
        self.picks: list[str] = []
        self.add("Manto", many)
        self.use(pet)
        self.again()

    def add(self, name: str, many: int) -> None:
        (self.at / "pics" / name).mkdir(parents=True)
        for i in range(many):
            Image.new("RGBA", (36, 36), (0, 160, 200, 255)).save(self.at / "pics" / name / f"{i + 1:02}.webp", lossless=True)

    def use(self, pet: str, **more) -> None:
        (self.at / "peddy.json").write_text(json.dumps({"pet": pet, "shown": True, **more}), encoding="utf-8")

    def again(self) -> Menu:
        """껐다 켠 것처럼."""
        self.book = Book(self.at / "mine.json", self.at / "peddy.json", PLAIN, self.at / "pics", {"네모": "Coco"}, COATS)
        self.menu = Menu(self.book, lambda n: Image.new("RGBA", (40, 30), "red"), self.picks.append)
        return self.menu

    def click(self, x: float, y: float) -> None:
        self.menu.move(x, y)
        self.menu.press(x, y)
        self.menu.release(x, y)

    def row(self, name: str) -> float:
        return FACES + self.book.side().index(name) * ROW + 22 - self.menu.slid

    def pull(self, x0: float, y0: float, x: float, y: float, steps: int = 1) -> None:
        """끌기만 하고 아직 놓지 않는다. steps가 1이면 한 번에 건너뛰는 아주 빠른 끌기다."""
        self.menu.move(x0, y0)
        self.menu.press(x0, y0)
        for i in range(1, steps + 1):
            self.menu.move(x0 + (x - x0) * i / steps, y0 + (y - y0) * i / steps)
            self.menu.draw(1, True)

    def carry(self, name: str, to: int) -> None:
        """캐릭터를 to번째 줄에 놓는다."""
        y = FACES + to * ROW + 22 - self.menu.slid
        self.pull(27, self.row(name), 27, y)
        self.menu.release(27, y)

    def put(self, i: int, to: int) -> None:
        """i번째 이모티콘을 to번째 칸에 놓는다."""
        a, b = middle(self.menu.cell(i)), middle(self.menu.cell(to))
        self.pull(*a, *b)
        self.menu.release(*b)

    def button(self, i: int, which: str) -> None:
        b = self.menu.cell(i)
        self.click(b[0] + (12 if which == "star" else 38), b[1] + 12)

    def roll(self, x: float, notches: float) -> None:
        self.menu.wheel(x, notches)
        for _ in range(60):
            self.menu.creep()
            self.menu.draw(1, True)

    def shown(self) -> list[int]:
        return [int(one.split("/")[1]) for one in self.menu.items]


def middle(box: tuple) -> tuple[float, float]:
    return (box[0] + box[2]) / 2, (box[1] + box[3]) / 2


def test_main_comes_first_and_falls_back_to_manto():
    d = Desk("Coco")
    assert d.book.side()[:3] == ["Coco", "Manto", "Bonk"]
    assert d.menu.view == "Manto" and len(d.menu.items) == 15
    d.add("Coco", 2)
    d.menu.open()       # 폴더만 넣으면 다음에 열 때 나온다
    assert d.menu.view == "Coco" and d.menu.items == ["Coco/01", "Coco/02"]


def test_coats_stand_together_at_first():
    d = Desk("Coco")
    side = d.book.side()
    assert len(side) == 20 and side[side.index("Inky"):][:3] == INKYS
    for colour, top in (("고등어", "Inky-mackerel"), ("치즈", "Inky-cheese"), ("기본", "Inky"), (3, "Inky"), (None, "Inky")):
        d.use("Inky", colour=colour)
        d.menu.check()
        assert d.book.main() == d.book.side()[0] == top and sorted(d.book.side()[:3]) == sorted(INKYS)
    d.use("Bonk", colour="치즈")        # 무늬는 Inky에만 있다
    assert d.book.main() == "Bonk"


def test_coats_join_right_below_inky_and_nothing_else_changes():
    d = Desk("Coco")
    kept = {"version": 2, "moved": {"icon": [3, 4]}, "favorites": ["Manto/02"], "recent": ["Manto/03"], "size": 200, "text": True, "home": "Manto",
            "order": ["Coco", "Manto", "Inky", "Bonk", "Pet3"], "sorted": {"Manto": ["Manto/05", "Manto/01"]}, "fixed": {"Manto": ["Manto/07"]}}
    (d.at / "mine.json").write_text(json.dumps(kept), encoding="utf-8")
    d.again()
    assert d.book.side()[:7] == ["Coco", "Manto", *INKYS, "Bonk", "Pet3"]
    assert json.loads((d.at / "mine.json").read_text(encoding="utf-8")) == kept
    assert d.menu.items[:3] == ["Manto/07", "Manto/05", "Manto/01"]
    d.use("Inky", colour="치즈")
    d.menu.check()
    assert d.book.main() == "Inky-cheese" and d.book.side()[0] == "Coco"     # 순서를 바꾼 적이 있으니 그대로
    d.carry("Inky", 0)      # 하나씩 따로 옮겨진다
    d.carry("Inky-cheese", 2)
    d.again()
    assert d.book.side()[:7] == ["Inky", "Coco", "Inky-cheese", "Manto", "Inky-mackerel", "Bonk", "Pet3"]
    now = json.loads((d.at / "mine.json").read_text(encoding="utf-8"))
    assert {k: v for k, v in now.items() if k != "order"} == {k: v for k, v in kept.items() if k != "order"}


def test_coats_have_their_own_folders():
    d = Desk("Inky")
    d.add("Inky", 1)
    d.add("Inky-cheese", 2)
    d.use("Inky", colour="치즈")
    d.menu.open()
    assert d.menu.view == "Inky-cheese" and d.menu.items == ["Inky-cheese/01", "Inky-cheese/02"]
    d.menu.go("Inky-mackerel")
    assert d.menu.items == [] and d.book.title("Inky-mackerel") == "Inky 고등어" and d.book.title("Coco") == "Coco"


def test_old_and_unknown_names():
    assert Desk("네모").book.main() == "Coco"
    assert Desk("없는 것").book.main() == "Manto"


def test_main_moves_to_the_top_only_until_you_sort():
    d = Desk("Coco")
    d.use("Bonk")
    d.menu.check()
    assert d.book.side()[:3] == ["Bonk", "Manto", "Coco"]       # 옮긴 적이 없으니 새 메인이 위로
    d.carry("Bonk", 2)      # 메인도 옮겨진다
    assert d.book.side()[:4] == ["Manto", "Coco", "Bonk", "Donut"]
    d.again()
    assert d.book.side()[:4] == ["Manto", "Coco", "Bonk", "Donut"]
    d.use("Donut")
    d.menu.check()
    assert d.book.main() == "Donut" and d.book.side()[:4] == ["Manto", "Coco", "Bonk", "Donut"]


def test_order_from_before_keeps_what_was_seen():
    d = Desk("Coco")
    (d.at / "mine.json").write_text(json.dumps({"order": ["Manto", "Donut", "Coco", "Bonk"], "home": "Manto"}), encoding="utf-8")
    d.again()
    assert d.book.side()[:4] == ["Coco", "Manto", "Donut", "Bonk"]
    d.use("Bonk")
    assert d.again().book.side()[:4] == ["Coco", "Manto", "Donut", "Bonk"] and d.book.home == "Manto"


def test_every_drop_lands_where_the_pointer_is():
    for frm in range(6):
        for to in range(6):
            d = Desk()
            name = d.book.side()[frm]
            want = [n for n in d.book.side() if n != name]
            want.insert(to, name)
            d.carry(name, to)
            assert d.book.side() == want, (frm, to)
    for frm in range(9):
        for to in (n for n in range(9) if n != frm):        # 제자리는 끌기가 아니라 누르기다
            d = Desk()
            want = [n for n in range(1, 16) if n != frm + 1]
            want.insert(to, frm + 1)
            d.put(frm, to)
            assert d.shown() == want and not d.picks, (frm, to)


def test_picked_one_rolled_out_of_sight():
    """01-01에 멈춘 까닭: 고른 캐릭터가 위로 다 나가면 그리다가 오류가 났다."""
    d = Desk("Coco")
    for view in ("Coco", "Manto", "Pet13"):
        d.menu.go(view)
        for scale in (1, 1.25, 1.5, 2):
            for slid in range(0, 560, 3):
                d.menu.slid = d.menu.to_slid = slid
                d.menu.draw(scale, True)


def wild(seed: int) -> None:
    import random
    rnd = random.Random(seed)
    d = Desk("Coco", 60)
    for turn in range(1000):
        x, y = rnd.uniform(-300, W + 300), rnd.uniform(-300, H + 300)
        if rnd.random() < .7:
            x, y = rnd.uniform(0, W), rnd.uniform(0, H)
        what = rnd.choice(("move", "move", "move", "press", "release", "right", "wheel", "cancel", "leave", "open", "creep", "use"))
        if what in ("move", "press", "release", "right"):
            getattr(d.menu, what)(x, y)
        elif what == "wheel":
            d.menu.wheel(x, rnd.uniform(-5, 5))
        elif what == "use":
            d.use(rnd.choice(NAMES))
            d.menu.check()
        elif what != "open" or turn % 7 == 0:
            getattr(d.menu, what)()
        d.menu.draw(rnd.choice((1, 1.5)), turn % 2 == 0)
    assert sorted(d.book.side()) == sorted(NAMES) and len(d.book.listed("Manto")) == 60


def test_any_wild_use_still_draws_1():
    wild(1)


def test_any_wild_use_still_draws_2():
    wild(2)


def test_any_wild_use_still_draws_3():
    wild(3)


def test_any_wild_use_still_draws_4():
    wild(4)


def test_drop_outside_or_a_closed_menu_changes_nothing():
    for x0, y0 in ((27, FACES + 22), (110, HEAD + 60)):
        for x, y in ((W + 200, 200), (-200, 200), (200, -200), (200, H + 200)):
            d = Desk()
            before = d.book.side(), d.shown()
            d.pull(x0, y0, x, y)
            assert d.menu.drag
            d.menu.release(x, y)
            assert (d.book.side(), d.shown()) == before and not d.picks and not d.menu.drag
        d.pull(x0, y0, x0, y0 + 130)
        d.menu.cancel()         # 끄는 중에 메뉴가 닫히거나 Teams 창이 바뀜
        d.menu.release(x0, y0 + 130)
        assert (d.book.side(), d.shown()) == before and not d.picks


def test_rolling_while_dragging():
    d = Desk(many=60)
    d.pull(*middle(d.menu.cell(0)), 110, 200)
    d.roll(110, -100)
    want = d.menu.target()
    assert want > 50
    d.menu.release(110, 200)
    assert d.shown().index(1) == want and not d.picks
    d = Desk()
    d.pull(27, d.row("Bonk"), 27, H - 10)
    for _ in range(300):        # 끝에 대고 있으면 저절로 굴러간다
        d.menu.creep()
    d.menu.release(27, H - 10)
    assert d.book.side()[-1] == "Bonk"


def test_pins():
    d = Desk(many=6)
    d.button(3, "pin")
    d.button(5, "pin")
    assert d.shown() == [6, 4, 1, 2, 3, 5] and not d.picks and not d.book.favorites
    d.put(0, 5)         # 고정한 것은 나머지 쪽으로 넘어가지 않는다
    assert d.shown() == [4, 6, 1, 2, 3, 5]
    d.put(4, 0)         # 나머지도 고정한 것 앞으로 가지 않는다
    assert d.shown() == [4, 6, 3, 1, 2, 5]
    d.again()
    assert d.shown() == [4, 6, 3, 1, 2, 5]
    d.button(0, "pin")
    d.button(0, "pin")
    assert d.shown() == [3, 1, 2, 4, 5, 6] and d.book.pins("Manto") == []


def test_each_screen_has_its_own_order():
    d = Desk(many=6)
    d.add("Coco", 4)
    d.menu.open()
    for i in (0, 1, 2):
        d.button(i, "star")
    d.put(0, 2)
    d.menu.go("Coco")
    d.button(3, "pin")
    d.menu.go(FAVORITES)
    assert d.shown() == [1, 2, 3]
    d.put(2, 0)
    d.button(1, "pin")
    assert d.shown() == [1, 3, 2]
    d.again()
    assert [[int(n[-2:]) for n in d.book.listed(v)] for v in ("Manto", "Coco", FAVORITES)] == [[2, 3, 1, 4, 5, 6], [4, 1, 2, 3], [1, 3, 2]]
    d.menu.go(FAVORITES)
    d.button(0, "star")     # 즐겨찾기에서 빼면 고정도 풀린다
    assert d.shown() == [3, 2] and d.book.pins(FAVORITES) == []


def test_recent_cannot_be_sorted():
    d = Desk()
    for one in ("Manto/01", "Manto/02", "Manto/03"):
        d.book.used(one)
    d.menu.go(RECENT)
    d.put(0, 2)
    assert d.shown() == [3, 2, 1] and not d.picks
    b = d.menu.cell(0)
    assert d.menu.hit(b[0] + 38, b[1] + 12)[0] == "one"


def test_new_pictures_come_last_once_sorted():
    d = Desk(many=3)
    d.put(0, 2)
    Image.new("RGBA", (9, 9)).save(d.at / "pics" / "Manto" / "00.webp", lossless=True)
    d.menu.open()
    assert d.shown() == [2, 3, 1, 0]


def test_broken_picture_is_an_empty_cell():
    d = Desk(many=3)
    (d.at / "pics" / "Manto" / "02.webp").write_bytes(b"no")
    d.menu.open()
    d.menu.draw(1, True)


def test_a_small_slip_is_still_a_press():
    d = Desk()
    x, y = middle(d.menu.cell(0))
    d.pull(x, y, x + 3, y + 3)
    d.menu.release(x + 3, y + 3)
    assert d.picks == ["Manto/01"]


def test_start_screen():
    d = Desk()
    for x, y, key in ((27, 26, FAVORITES), (27, 70, RECENT), (27, d.row("Coco"), "Coco")):
        d.menu.right(x, y)
        d.menu.draw(1, False)
        d.click(*middle(d.menu.asked()))
        assert d.book.home == key and not d.menu.ask
        assert d.again().view == key
    d.menu.right(27, d.row("Coco"))
    d.click(*middle(d.menu.asked()))        # 한 번 더 누르면 풀린다
    assert d.book.home is None and d.again().view == "Manto"
    d.menu.right(200, 200)
    assert not d.menu.ask       # 이모티콘 위에서는 나오지 않는다


def test_pick_star_size_pin():
    d = Desk()
    b = d.menu.cell(4)
    d.click(*middle(b))
    assert d.picks == ["Manto/05"]
    d.click(b[0] + 12, b[1] + 12)
    assert d.picks == ["Manto/05"] and d.book.favorites == ["Manto/05"]
    d.click(27, 26)
    assert d.menu.view == FAVORITES and d.menu.items == ["Manto/05"]
    d.click(d.menu.cell(0)[0] + 12, d.menu.cell(0)[1] + 12)
    assert d.menu.items == [] and d.book.favorites == []
    d.click(*middle(d.menu.cta()))
    assert d.menu.view == "Manto"
    for x, size in ((236, 120), (276, 160), (316, 200)):
        d.click(x, 24)
        assert d.again().book.size == size
    d.click(355, 24)
    assert d.menu.pinned and d.menu.busy()


def test_text_on_and_off():
    d = Desk()
    (d.at / "pics" / "Manto" / "notext").mkdir()
    Image.new("RGBA", (36, 36), (250, 0, 0, 255)).save(d.at / "pics" / "Manto" / "notext" / "02.webp", lossless=True)
    d.menu.open()
    assert d.book.text and len(d.menu.items) == 15 and d.book.path("Manto/02").parent.name == "Manto"
    d.button(1, "star")
    d.button(1, "pin one")
    kept = d.menu.items, d.book.pins("Manto"), d.book.favorites
    on = d.menu.draw(1, True)
    d.click(179, 24)
    off = d.menu.draw(1, True)
    x, y = (round(v) + 12 for v in middle(d.menu.cell(0)))
    assert on.getpixel((x, y))[:3] == (0, 160, 200) and off.getpixel((x, y))[:3] == (250, 0, 0)
    for _ in range(2):      # 껐다 켜도
        assert not d.book.text and (d.menu.items, d.book.pins("Manto"), d.book.favorites) == kept
        assert d.book.path("Manto/02").parent.name == "notext" and d.book.path("Manto/01").parent.name == "Manto"     # 없으면 글자 있는 것
        d.again()
    d.click(200, 24)
    assert d.again().book.text and d.picks == []


def test_recent_has_the_last_one_first():
    d = Desk()
    for one in ("Manto/01", "Manto/02", "Manto/01"):
        d.book.used(one)
    d.click(27, 70)
    assert d.menu.items == ["Manto/01", "Manto/02"]


def test_wheel_shows_all_of_60_and_all_characters():
    d = Desk(many=60)
    assert len(d.menu.items) == 60
    d.roll(200, -100)
    assert abs(d.menu.cell(59)[3] - (H - 8)) < 1
    d.click(*middle(d.menu.cell(59)))
    assert d.picks == ["Manto/60"]
    d.roll(200, 100)
    assert d.menu.down == 0
    d.roll(27, -100)
    assert d.row("Pet12") < H
    d.click(27, d.row("Pet11"))
    assert d.menu.view == "Pet11" and d.menu.items == []


def test_half_hidden_cell_is_not_picked_through_the_head():
    d = Desk(many=24)
    d.roll(200, -1)
    d.click(SIDE_X, HEAD - 10)
    assert d.picks == []


SIDE_X = 120


def test_broken_settings_and_lost_pictures():
    d = Desk()
    for text in ("{", "[]", '{"favorites": 3, "order": [1, "Coco", "Gone"], "size": "x", "home": 5, "moved": []}'):
        (d.at / "mine.json").write_text(text, encoding="utf-8")
        d.again()
        assert d.menu.view == "Manto" and sorted(d.book.side()) == sorted(NAMES) and d.book.size == 160
    d.book.star("Manto/99")
    d.click(27, 26)
    assert d.menu.items == []


def test_peddy_settings_are_never_written():
    d = Desk("Coco")
    before = (d.at / "peddy.json").read_bytes(), (d.at / "peddy.json").stat().st_mtime_ns
    d.carry("Bonk", 4)
    d.click(316, 24)
    assert before == ((d.at / "peddy.json").read_bytes(), (d.at / "peddy.json").stat().st_mtime_ns)


def test_draws_every_screen_at_every_scale():
    d = Desk("Coco")
    for scale in (1, 1.25, 1.5, 2):
        for dark in (False, True):
            for view in (FAVORITES, RECENT, "Manto", "Pet9", "Inky-cheese"):
                d.menu.go(view)
                d.menu.move(100, 100)
                assert d.menu.draw(scale, dark).size == (round(W * scale) + 2 * round(12 * scale), round(H * scale) + 2 * round(12 * scale))
            assert button(Image.new("RGBA", (30, 20), "red"), scale, 28, dark, True).width == round(28 * scale)
