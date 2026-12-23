import random

import pytest
from PIL import Image, ImageDraw

from peddy import art
from peddy.pet import Motion, lowest, place, speed
from peddy.sources import Item


# ---- pictures

def test_the_six_built_in_pets():
    pets = art.catalog((art.BUILT_IN,))
    assert {n: p.flies for n, p in pets.items()} == {
        "콩콩이": False, "링달팽이": False, "네모등딱지": False, "빙글씨앗": True, "꼬마가오리": True, "솜나방": True}
    assert art.DEFAULT in pets
    for p in pets.values():
        img = art.load(p)
        corner = [img.getpixel(at)[3] for at in ((0, 0), (img.width - 1, 0))]
        assert img.mode == "RGBA" and min(corner) == 0, p.name


def test_a_picture_in_the_folder_is_a_new_pet(tmp_path):
    for name in ("run-말.png", "fly-드래곤.PNG", "불사조.jpg", "notes.txt"):
        (tmp_path / name).write_bytes(b"x")
    pets = art.catalog((tmp_path, tmp_path / "missing"))
    assert {n: p.flies for n, p in pets.items()} == {"말": False, "불사조": False, "드래곤": True}


def test_your_own_picture_replaces_one_with_the_same_name(tmp_path):
    (tmp_path / "fly-콩콩이.png").write_bytes(b"x")
    assert art.catalog((art.BUILT_IN, tmp_path))["콩콩이"].path.parent == tmp_path


def test_background_goes_but_white_inside_stays():
    img = Image.new("RGB", (100, 100), "white")
    d = ImageDraw.Draw(img)
    d.ellipse((10, 20, 89, 79), fill="red", outline="black", width=5)
    d.ellipse((25, 40, 39, 54), fill="white", outline="black", width=3)   # an eye
    d.ellipse((60, 40, 74, 54), fill="white", outline="black", width=3)   # a hole
    out = art.cutout(img, holes=((67, 47),))
    assert abs(out.width - 80) <= 2 and abs(out.height - 60) <= 2
    left, top = 10, 20
    assert out.getpixel((0, 0))[3] == 0
    assert out.getpixel((32 - left, 47 - top)) == (255, 255, 255, 255)
    assert out.getpixel((67 - left, 47 - top))[3] == 0


def test_a_see_through_picture_keeps_its_white():
    img = Image.new("RGBA", (50, 50))
    ImageDraw.Draw(img).rectangle((10, 10, 39, 39), fill="white")
    out = art.cutout(img)
    assert out.size == (30, 30) and out.getpixel((0, 0)) == (255, 255, 255, 255)


# ---- speed and moving

def test_less_left_is_slower_and_nothing_left_stops():
    got = [speed(v) for v in (1.0, 0.6, 0.3, 0.1, 0.01)]
    assert got == sorted(got, reverse=True) and got[-1] > 0
    assert speed(0.0) == speed(0.004) == 0
    assert speed(None) > 0


def test_the_item_with_the_least_energy_counts():
    assert lowest([Item("a", (), 0.9), Item("b", ()), Item("c", (), 0.2)]) == 0.2
    assert lowest([Item("b", ())]) is None and lowest([]) is None


@pytest.mark.parametrize("flies", [False, True])
def test_it_stays_between_the_edges_and_faces_where_it_goes(flies):
    m, last, seen = Motion(flies, 150, random.Random(3)), 150, set()
    for _ in range(3000):
        pose = m.step(0.033, 95, 100, 300)
        assert 100 <= pose.x <= 300 and pose.up >= -3
        if 100 < pose.x < 300 and pose.x != last:
            assert pose.left == (pose.x < last)
            seen.add(pose.left)
        last = pose.x
    assert seen == {True, False}


@pytest.mark.parametrize("flies", [False, True])
def test_it_lands_and_rests_then_goes_on(flies):
    m = Motion(flies, 200, random.Random(1))
    for _ in range(50):
        m.step(0.033, 95, 0, 1000)
    for _ in range(60):
        pose = m.step(0.033, 0, 0, 1000)
    x = pose.x
    assert (pose.up, pose.lean) == (0, 0) and m.step(1, 0, 0, 1000).x == x
    assert m.step(0.1, 95, 0, 1000).x != x


def test_it_waits_while_the_bubble_is_open():
    m = Motion(False, 200, random.Random(1))
    m.step(0.1, 95, 0, 1000)
    x = m.x
    for _ in range(40):
        pose = m.step(0.033, 95, 0, 1000, still=True)
    assert (pose.x, pose.up) == (x, 0)


def test_the_ground_is_the_taskbar_or_the_bottom_of_the_screen():
    screen, work = (0, 0, 1920, 1080), (0, 0, 1920, 1032)
    assert place(screen, work, (0, 1032, 1920, 1080)) == (0, 1920, 1080, 1032)
    assert place(screen, screen, (0, 1078, 1920, 1126)) == (0, 1920, 1080, 1080)      # hidden by itself
    assert place(screen, (60, 0, 1920, 1080), (0, 0, 60, 1080)) == (60, 1920, 1080, 1080)  # at the left side
    assert place(screen, screen, None) == (0, 1920, 1080, 1080)
