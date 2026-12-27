import json
from datetime import date, datetime
from types import SimpleNamespace

import pytest
from PIL import Image, ImageFont

from peddy import app, art, pet, sources, store


@pytest.fixture
def make(tmp_path, monkeypatch):
    """An App without a window; `opened` and `closed` are the pets whose window was opened or closed."""
    monkeypatch.setattr(store, "SETTINGS", tmp_path / "home" / "settings.json")
    opened, closed = [], []
    monkeypatch.setattr(pet, "PetWindow", lambda a, p, hue: opened.append(p.name) or SimpleNamespace(
        pet=p, bubble=None, close=lambda: closed.append(p.name), figure_in=lambda hue: None, dress=lambda figure: None))

    def build(settings=None):
        a = app.App.__new__(app.App)
        a.settings, a.pet, a.notify, a.update_tray = settings or {}, None, None, None
        a.shift, a.sleeping, a.hour, a.worn, a.day = 0, False, 9, "", app.date.today()
        a.pets = art.catalog((art.BUILT_IN,))
        a.opened, a.closed = opened, closed
        return a
    return build


def test_hiding_picking_and_showing(make):
    a = make()
    a.apply_pet()                # shown from the first start
    a.set_shown(False)
    assert a.closed == [art.DEFAULT] and a.pet is None
    a.pick_pet("Mochi")
    assert a.opened == [art.DEFAULT, "Mochi"]
    assert json.loads(store.SETTINGS.read_text("utf-8")) == {"shown": True, "pet": "Mochi"}


def test_a_picked_pet_whose_picture_is_gone(make):
    assert make({"pet": "불사조"}).pet_name() == make().pet_name() == art.DEFAULT


def test_manto_comes_first_and_a_picked_pet_stays(make):
    a = make()
    assert a.pet_name() == "Manto" and a.pets["Manto"].flies
    assert make({"pet": "Donut"}).pet_name() == make({"pet": "링달팽이"}).pet_name() == "Donut"


def test_a_pet_picked_under_its_old_name(make):
    assert make({"pet": "꼬마가오리"}).pet_name() == "Manto"
    assert set(art.OLD_NAMES.values()) <= set(art.catalog((art.BUILT_IN,)))


def test_a_bad_picture_hides_the_pet_and_says_so(make, monkeypatch):
    def broken(a, p, hue):
        raise OSError("not a picture")
    monkeypatch.setattr(pet, "PetWindow", broken)
    a, told = make(), []
    a.notify = lambda text, title: told.append(text)
    a.apply_pet()
    assert a.pet is None and not a.shown() and "그림" in told[0]


def test_reading_goes_on_after_an_error(make, monkeypatch):
    def broken():
        raise RuntimeError("bad round")
    monkeypatch.setattr(sources, "read_all", broken)
    a, later = make(), []
    a.root = SimpleNamespace(after=lambda ms, fn: later.append(ms))
    a.tick()
    assert later == [app.READ_MS]


def test_the_tray_icon_is_the_pet(make):
    a = make({"pet": "Mochi"})
    assert app.tray_image(a).size == (64, 64)
    assert app.tray_image(a).tobytes() != app.tray_image(make()).tobytes()


def test_it_tells_the_hour_once_and_only_on_the_hour(make):
    a, said = make(), []
    a.pet = SimpleNamespace(announce=lambda line, trick: said.append(line.text))
    for h, m in ((9, 59), (10, 0), (10, 0), (12, 0), (15, 20)):   # 15:20: the computer slept through 15:00
        a.strike(datetime(2026, 12, 23, h, m))
    assert said == ["오전 10시가 됐어요", "낮 12시가 됐어요"]
    a.settings["chime"] = False
    a.strike(datetime(2026, 12, 23, 16, 0))
    assert len(said) == 2


def test_the_picked_colour_is_kept_and_an_unknown_one_ignored(make):
    a = make()
    a.pick_colour("분홍")
    assert a.hue() == 332 and json.loads(store.SETTINGS.read_text("utf-8"))["colour"] == "분홍"
    assert make({"colour": "무지개"}).hue() is None


def test_its_place_is_kept_and_forgotten(make):
    a = make({"pet": "Manto"})
    assert a.stays_at() is None
    a.pet = SimpleNamespace(pet=a.pets["Manto"], motion=SimpleNamespace(x=812.4), close=lambda: None)
    a.set_staying(True)
    assert a.stays_at() == json.loads(store.SETTINGS.read_text("utf-8"))["stay"] == 812
    a.set_staying(False)
    assert a.stays_at() is None and make({"stay": True}).stays_at() is None


def test_a_coat_is_offered_and_kept_for_its_pet_only(make):
    a = make({"pet": "Inky", "colour": "치즈"})
    assert a.colour() == "치즈" and a.hue() is None and a.colours()[:3] == ("원래 색", "치즈", "고등어")
    a.settings["pet"] = "Manto"
    assert a.colour() == "원래 색" and "치즈" not in a.colours()


WINDOW = pet.PetWindow   # `make` puts another in its place
CLOCK = sources.Item("지금", ("12월 24일 목요일 오전 10:00",))
LEFT = sources.Item("Gemini", ("5시간 80% 남음",), 0.8, gauge=(0.8, 0.9))
SIGN_IN = sources.Item("Claude (구독)", ("다시 로그인이 필요해요",), gauge=(None, None), mark="!")
ANSWER = sources.Item("Claude", ("new",))


@pytest.mark.parametrize("items, shown", [
    ([CLOCK, LEFT, SIGN_IN], [LEFT, SIGN_IN]),
    ([CLOCK, SIGN_IN], [SIGN_IN]),           # a login that ran out is a quota too
    ([CLOCK], [CLOCK])])
def test_a_click_shows_the_quotas_or_else_the_time(make, monkeypatch, items, shown):
    a, opened = make(), []
    monkeypatch.setattr(pet, "Bubble", lambda owner, full: opened.append(full) or SimpleNamespace(
        full=full, buttons=[], close=lambda: setattr(owner, "bubble", None)))
    window = WINDOW.__new__(WINDOW)
    window.app, window.bubble, window.card, window.motion = a, None, None, SimpleNamespace(wake=lambda: None)
    a.items, a.answer = items, None
    assert a.told() == shown
    window.click(full=True)                  # nothing said yet: the same bubble as after a left click
    assert opened == [False]
    window.click()
    assert window.bubble is None
    a.answer = ANSWER
    assert a.told() == shown                 # the answer is only for the right button
    window.click()
    window.click(full=True)
    assert opened == [False, False, True] and window.bubble.full
    a.settings["answers"] = False
    window.click(full=True)
    assert opened[-1] is False


def test_new_versions_are_not_said_again_after_they_were_in_the_bubble(make, monkeypatch):
    new = lambda title: app.Line(title, "", app.theme.NEW)
    window = WINDOW.__new__(WINDOW)
    window.app, window.bubble, window.card, window.news, window.motion = make(), None, None, [], SimpleNamespace(wake=lambda: None)
    window.app.items, window.app.answer = [CLOCK], None
    other = app.Line("Gemini", "50%", ("#000000", "#ffffff"))
    for line in (new("Peddy"), other, new("two")):      # nobody was there to hear the first one
        window.announce(line)
    assert [n[0].title for n in window.news] == ["Gemini", "two"]
    buttons = []
    monkeypatch.setattr(pet, "Bubble", lambda owner, full: SimpleNamespace(
        full=full, buttons=buttons, close=lambda: setattr(owner, "bubble", None)))
    window.click()
    assert len(window.news) == 2
    window.click()
    buttons.append("받기")
    window.click()
    assert [n[0].title for n in window.news] == ["Gemini"]


def test_the_last_answer_is_kept_until_it_is_switched_off(monkeypatch):
    a = app.App.__new__(app.App)
    a.items, a.answer, a.settings = [sources.Item("x", ("1",))], None, {}
    said = []
    a.pet = type("Pet", (), {"announce": lambda self, line, keep: said.append(line.text)})()
    got = [[("usage", sources.Item("q", ("50%", "60%"))), ("answers", sources.Item("Claude", ("new",)))], []]
    monkeypatch.setattr(sources, "read_news", lambda: got.pop(0))
    a.tell()
    a.tell()
    assert said == ["50%\n60%", "new"] and a.last_answer().lines == ("new",)
    a.settings["answers"] = False
    assert a.last_answer() is None


def test_the_paces_are_kept_and_an_unknown_one_is_the_usual(monkeypatch):
    a = app.App.__new__(app.App)
    a.settings = {"pet_pace": "?"}
    monkeypatch.setattr(app.App, "save", lambda self: None)
    assert a.pace("pet_pace") == a.pace("text_pace") == 1
    a.pick_pace("text_pace", "느리게")
    assert a.pace("text_pace") < 1 == a.pace("pet_pace")


def test_a_line_of_the_character_menu():
    font = ImageFont.load_default(12)
    picture = Image.new("RGBA", (26, 26), "red")
    a, b = (app.menu_line(n, ["Manto", "Bo"], picture, n == "Bo", font, (0, 0, 0), 18) for n in ("Manto", "Bo"))
    assert a.size == b.size
    at = round(font.getlength("Manto")) + 36 + 13
    assert a.getpixel((at, 13)) == b.getpixel((at, 13)) == (255, 0, 0, 255)
    left = (0, 0, 14, a.height)
    assert not a.crop(left).getbbox() and b.crop(left).getbbox()   # the dot of the picked one
    assert app.menu_line("A longer line", ["Bo"], None, False, font, (0, 0, 0), 18).width > 60


def test_a_coat_of_another_size_gets_a_window_of_that_size(make, monkeypatch):
    closed = []
    monkeypatch.setattr(pet, "Sprite", lambda top, w, h: SimpleNamespace(w=w, h=h, close=lambda: closed.append(w)))
    a = make({"pet": "Inky"})
    a.px = round
    window = WINDOW.__new__(WINDOW)
    window.grown = 1
    window.app, window.pet, window.sprite, window.top = a, a.pets["Inky"], None, SimpleNamespace(geometry=lambda size: None)
    window.dress(window.figure_in(None))
    window.sprite = pet.Sprite(None, window.side, window.side)
    for colour in ("치즈", "고등어", "원래 색", "치즈", "분홍"):
        a.settings["colour"] = colour
        window.dress(window.figure_in(a.hue()))
        img = window.figure.picture()
        assert (window.sprite.w, window.sprite.h) == img.size == (window.side, window.side), colour
    assert closed      # the old ones are given back


def test_the_size_is_kept_and_an_unknown_one_is_the_first(make):
    a = make()
    a.pet = SimpleNamespace(pet=a.pets["Manto"], motion=SimpleNamespace(x=400.0), resize=lambda: a.opened.append(a.size()), close=lambda: None)
    assert a.size() == 1 and list(pet.GROWN) == [1, 2, 3] and pet.GROWN[1] == 1
    a.pick_size(3)
    assert a.opened == [3] and json.loads(store.SETTINGS.read_text("utf-8"))["size"] == 3
    a.set_staying(True)
    assert a.stays_at() == 400 * pet.GROWN[3]      # the same place at any size
    assert [make({"size": n}).size() for n in (0, 4, "3", True, 2.0, None, [])] == [1] * 7


@pytest.mark.parametrize("moving", [False, True])
def test_space_while_held_makes_it_stay_and_go_about_again(make, monkeypatch, moving):
    closed = []
    monkeypatch.setattr(pet, "Space", lambda: SimpleNamespace(pressed=lambda: True, close=lambda: closed.append(1)))
    a = make({"pet": "Inky", "size": 3})
    a.s, a.items = 1.0, []
    window = WINDOW.__new__(WINDOW)
    window.app, window.pet, window.bubble, window.card, window.space, window.news = a, a.pets["Inky"], None, None, None, []
    window.grown, window.sink, window.sleepy, window.x, window.head = 2, 5, False, 600, 650
    window.figure = SimpleNamespace(width=60, height=40, hat=0)
    window.top = SimpleNamespace(winfo_pointerxy=lambda: (600, 400))
    window.track = SimpleNamespace(length=2000, nearest=lambda x, y: x, at=lambda t: (t, 700, SimpleNamespace(area=(0, 0, 2000, 700))))
    window.motion, window.close, a.pet = pet.Motion(False, 300), lambda: None, window
    for stays, says in ((600, "여기"), (None, "돌아다닐")):
        window.press(None)
        window.held.update(moving=moving, now=(600, 400))
        window.pin()
        assert a.stays_at() == stays and window.held is None and window.space is None and says in window.news[-1][0].text
        window.release(None)        # the mouse button comes up later, which is no click
        assert window.bubble is None and a.stays_at() == stays
    assert len(closed) == 2 and len(window.news) == 1


def test_hugo_is_half_as_large_again(make, tmp_path):
    a = make()
    a.px = round
    window = WINDOW.__new__(WINDOW)
    window.app, window.grown = a, 1
    tall = {}
    for name in ("Hugo", "Pip"):
        window.pet = a.pets[name]
        tall[name] = window.figure_in(None).height
    assert tall == {"Hugo": 63, "Pip": 42}
    own = Image.new("RGBA", (60, 100))
    own.paste((200, 40, 40, 255), (10, 10, 50, 90))
    own.save(tmp_path / "run-Hugo.png")
    window.pet = art.catalog((tmp_path,))["Hugo"]
    assert window.figure_in(None).height == 42      # one of your own is as large as any


@pytest.mark.parametrize("dots", [False, True])
@pytest.mark.parametrize("name", ["Hugo", "Lime", "Manto"])
def test_every_size_is_larger_and_stays_in_its_place(make, monkeypatch, name, dots):
    monkeypatch.setattr(pet, "Sprite", lambda top, w, h: SimpleNamespace(w=w, h=h, close=lambda: None))
    a = make({"pet": name, "style": "dots" if dots else "smooth"})
    a.s, a.px = 1.0, round
    window = WINDOW.__new__(WINDOW)
    window.app, window.pet, window.bubble, window.grown = a, a.pets[name], None, 1
    window.sprite, window.top = None, SimpleNamespace(geometry=lambda size: None)
    window.motion = pet.Motion(False, 600)
    window.motion.goal = 900.0
    window.dress(window.figure_in(None))
    window.sprite = pet.Sprite(None, window.side, window.side)
    first, heights = window.figure.height, []
    for n, times in pet.GROWN.items():
        a.settings["size"] = n
        window.resize()
        heights.append(window.figure.height)
        assert heights[-1] == pytest.approx(first * times, abs=1) and window.sprite.w == window.side
        assert window.motion.x * window.s == pytest.approx(600) and window.motion.goal * window.s == pytest.approx(900)
        assert window.kept * 4 * window.side ** 2 <= 2 * pet.KEPT_BYTES
        for look in ("move", "held", "trick"):
            box = window.figure.picture(look).getchannel("A").getbbox()
            assert min(box[0], box[1], window.side - box[2], window.side - box[3]) >= 0
    assert heights == sorted(set(heights))


@pytest.mark.parametrize("name, flies, crawls, sink", [("Inky", False, False, 5), ("Manto", True, False, 1), ("Lime", False, True, 5)])
def test_what_walks_stands_a_little_into_the_taskbar(make, name, flies, crawls, sink):
    a = make()
    a.s, a.items = 1.0, []
    a.px = round
    window = WINDOW.__new__(WINDOW)
    window.app, window.bubble, window.held, window.sleepy, window.sprite = a, None, None, False, None
    window.pet = art.Pet(name, flies, a.pets["Inky"].path, crawls)
    window.sink, window.grown = 1 if flies else pet.SINK, 1
    window.figure = SimpleNamespace(width=60, height=40, hat=0)
    window.track = SimpleNamespace(length=1000, at=lambda t: (t, 700, SimpleNamespace(area=(0, 0, 1000, 700))))
    window.motion = SimpleNamespace(x=300, step=lambda *args, **more: pet.Pose(300, 0, 1, 0, 1, 0))
    assert window.live(0.02)[1] + 40 / 2 == 700 + sink      # its feet


@pytest.fixture
def on(monkeypatch):
    """Set the day the app thinks it is."""
    def set_day(*day):
        monkeypatch.setattr(app, "date", type("Day", (date,), {"today": classmethod(lambda cls: date(*day))}))
    return set_day


def wears(a, name=None):
    return a.dressed(a.pets[name or a.pet_name()]).wears


def test_it_dresses_for_the_month(make, on):
    a = make({"pet": "Pip"})
    december = []
    for day in range(1, 32):
        on(2026, 12, day)
        december.append(wears(a))
        assert wears(make({"pet": "Pip"})) == december[-1]      # the same after a restart
    assert set(december) == {"santa", "rudolph"} and 8 <= december.count("santa") <= 23
    on(2027, 1, 1)
    assert wears(a) == "newyear" and a.wardrobe() == app.BY_MONTH
    months = []
    for month in range(1, 12):
        on(2027, month, 1)
        months.append(wears(a))
    assert months == ["newyear", "hanbok", "school", "blossom", "carnation", "rain", "beach", "summer", "chuseok", "halloween", "autumn"]
    on(2027, 2, 1)
    assert wears(a, "Echo") == "hanbok"


def test_an_outfit_for_some_days_goes_before_that_of_the_month(make, on, monkeypatch, tmp_path):
    for key, name in (("autumn", "run-Pip"), ("pepero", "run-Pip"), ("autumn", "run-Coco")):
        (tmp_path / key).mkdir(exist_ok=True)
        (tmp_path / key / f"{name}.png").write_bytes(b"x")
    monkeypatch.setattr(art, "CLOTHES", tmp_path)
    a = make({"pet": "Pip"})
    worn = {name: [] for name in ("Pip", "Coco", "Maple")}
    for day in range(1, 31):
        on(2027, 11, day)
        for name, days in worn.items():
            days.append(wears(a, name))
    assert worn["Pip"] == ["autumn"] * 4 + ["pepero"] * 7 + ["autumn"] * 19
    assert worn["Coco"] == ["autumn"] * 30 and worn["Maple"] == [""] * 30     # no drawings of it: that of the month, or none
    on(2027, 11, 8)
    a.pick_outfit(app.BARE)
    assert wears(a) == ""                   # only without a pick
    a.pick_outfit("단풍 목도리")
    assert wears(a) == "autumn"
    a.pick_outfit("빼빼로데이")
    on(2027, 11, 20)
    assert wears(a) == "pepero"             # picked by hand it stays for the month, like any other
    on(2027, 12, 1)
    assert a.wardrobe() == app.BY_MONTH


def test_every_pet_has_something_to_wear_all_year(make, on):
    a = make()
    for month in range(1, 13):
        for day in (1, 11, 25):
            on(2026, month, day)
            assert all(wears(a, name) for name in a.pets), (month, day)


def test_a_pet_without_drawings_in_an_outfit_wears_another_or_none(make, on, monkeypatch, tmp_path):
    (tmp_path / "santa").mkdir()
    (tmp_path / "santa" / "run-Pip.png").write_bytes(b"x")
    monkeypatch.setattr(art, "CLOTHES", tmp_path)
    a = make({"pet": "Hugo"})
    for day in range(1, 32):
        on(2026, 12, day)
        assert wears(a) == "" and wears(a, "Pip") == "santa"
    a.pick_outfit("산타")
    assert a.wardrobe() == "산타" and wears(a) == "" and not a.has("산타")


def test_an_outfit_picked_by_hand_is_for_the_month_and_none_stays(make, on):
    on(2026, 12, 25)
    a = make({"pet": "Pip"})
    a.pick_outfit("새해")
    assert wears(a) == "newyear" and json.loads(store.SETTINGS.read_text("utf-8"))["outfit_month"] == "2026-12"
    on(2026, 12, 31)
    assert wears(a) == "newyear"
    a.pick_outfit("루돌프")
    on(2027, 1, 1)
    assert a.wardrobe() == app.BY_MONTH and wears(a) == "newyear"
    a.pick_outfit("산타")
    assert wears(a) == "santa"
    on(2027, 2, 1)
    assert wears(a) == "hanbok"
    a.pick_outfit(app.BARE)
    on(2027, 12, 3)
    assert a.wardrobe() == app.BARE and wears(a) == ""
    a.pick_outfit(app.BY_MONTH)
    assert wears(a) in ("santa", "rudolph")
    assert make({"outfit": "우주복", "outfit_month": "2027-12"}).wardrobe() == make({"outfit": []}).wardrobe() == app.BY_MONTH


def test_it_changes_while_it_runs(make, on):
    on(2026, 12, 31)
    a, told = make({"pet": "Inky", "colour": "치즈"}), []
    a.update_tray = lambda: told.append(a.day)
    a.worn = wears(a)

    def dress(figure):
        a.worn = figure
    a.pet = SimpleNamespace(pet=a.pets["Inky"], figure_in=lambda hue: wears(a), dress=dress)
    a.change_clothes()
    assert told == [] and a.worn in ("santa", "rudolph")
    on(2027, 1, 1)
    a.change_clothes()
    a.change_clothes()
    assert a.worn == "newyear" and told == [date(2027, 1, 1)]
    a.pet = None                        # hidden: the menu still has to follow the month
    on(2027, 2, 1)
    a.change_clothes()
    assert len(told) == 2


def test_the_window_draws_the_outfit(make, on, monkeypatch):
    monkeypatch.setattr(pet, "Sprite", lambda top, w, h: SimpleNamespace(w=w, h=h, close=lambda: None))
    on(2027, 1, 10)
    a = make({"pet": "Inky", "colour": "고등어"})
    a.px = round
    window = WINDOW.__new__(WINDOW)
    window.app, window.pet, window.sprite, window.top, window.grown = a, a.pets["Inky"], None, SimpleNamespace(geometry=lambda size: None), 1
    window.dress(window.figure_in(None))
    window.sprite = pet.Sprite(None, window.side, window.side)
    assert a.worn == window.figure.wears == "newyear"
    a.pet = window
    window.close = lambda: None
    before = app.tray_image(a).tobytes()
    a.pick_outfit(app.BARE)
    assert a.worn == window.figure.wears == "" and window.sprite.w == window.side
    assert app.tray_image(a).tobytes() != before


def test_the_menu_of_outfits(make, on, monkeypatch, tmp_path):
    """Built as in run_tray, with a tray that only keeps its menu."""
    pystray = pytest.importorskip("pystray", exc_type=ImportError)
    kept = []
    monkeypatch.setattr(app, "tray_icon", lambda a, name, image, title, menu: kept.append(menu) or SimpleNamespace(run_detached=lambda ready: None))
    on(2026, 12, 25)
    a = make({"pet": "Echo"})
    a.call = lambda fn: fn()
    app.run_tray(a)
    items = {i.text: i for i in next(i for i in kept[0].items if i.text == "옷").submenu.items}
    assert list(items) == ["자동", "안 입음", *art.OUTFITS] and len(items) == 16
    assert [n for n, i in items.items() if i.checked] == ["자동"]
    assert [i.enabled for i in items.values()] == [True] * len(items)
    items["안 입음"](None)
    assert [n for n, i in items.items() if i.checked] == ["안 입음"]
    monkeypatch.setattr(art, "CLOTHES", tmp_path)
    a.pick_pet("Hugo")
    assert [n for n, i in items.items() if i.enabled] == ["자동", "안 입음"]       # as if it had no clothes
    outfits = next(i for i in kept[0].items if i.text == "옷")
    assert outfits.visible
    monkeypatch.setattr(art, "CLOTHES", tmp_path / "left out")       # installed without them
    assert not outfits.visible
    for day in ((2026, 12, 25), (2027, 11, 8)):
        on(*day)
        a.pick_outfit("산타")                # from before
        assert wears(a) == ""
        a.pick_outfit(app.BY_MONTH)
        assert all(wears(a, name) == "" for name in a.pets)
