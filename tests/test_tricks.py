"""The newer tricks: two rows of drawings for each pet, beside the trick it had before."""
import random

import pytest

from peddy import art, figure
from peddy.motion import GROUNDED, SHOW, TRICKS, Motion

PETS = art.catalog((art.BUILT_IN,))
NEW = [n for n, p in PETS.items() if figure.tricks_file(p)]


def test_all_but_hugo_and_lime_have_them():
    assert len(NEW) == 16 and set(PETS) - set(NEW) == {"Hugo", "Lime"}


@pytest.mark.parametrize("pet", [PETS[n] for n in NEW] + [art.coated(PETS["Inky"], c) for c in art.COATS["Inky"]], ids=lambda p: p.path.stem)
def test_drawings(pet):
    rows = figure.in_cells(figure.tricks_file(pet))
    assert [len(r) for r in rows] == [figure.SHOWN] * 2
    for cell in (c for r in rows for c in r):
        box = cell.getchannel("A").point(figure.slope(40, 41)).getbbox()
        assert box and box[0] > 0 and box[1] > 0 and box[2] < figure.CELL and box[3] < figure.CELL


@pytest.mark.parametrize("name", ["Coco", "Echo"])
def test_clothes_go_in_a_puff_and_come_back(name):
    bare, worn = (figure.Figure(p, 60, 42) for p in (PETS[name], art.dressed(PETS[name], "산타")))
    assert [len(r) for r in bare.shows] == [16, 16] and [len(r) for r in worn.shows] == [22, 22]
    assert worn.shows[0][3].tobytes() == bare.shows[0][0].tobytes()


@pytest.mark.parametrize("coat", art.COATS["Inky"])
def test_a_coat_has_its_own(coat):
    pet = art.coated(PETS["Inky"], coat)
    bare, black = figure.Figure(pet, 60, 42), figure.Figure(PETS["Inky"], 60, 42)
    assert [len(r) for r in bare.shows] == [16, 16] and bare.shows[0][5].tobytes() != black.shows[0][5].tobytes()
    assert [len(r) for r in figure.Figure(art.dressed(pet, "산타"), 60, 42).shows] == [22, 22]


def test_the_old_trick_stays_one_of_three():
    m = Motion(False, 0, TRICKS["Coco"], rng=random.Random(1), shows=2, newer=True)
    seen = set()
    for _ in range(40):
        m.trick_u = None
        m.do_trick()
        seen.add(m.step(0.3, 0, -9, 9, 11).look)
    assert seen == {"trick", "show0", "show1"}


def test_a_flyer_comes_down_to_the_soil():
    m = Motion(True, 0, TRICKS["Twirl"], shows=2, newer=True, grounded=GROUNDED["Twirl"])
    m.pause = m.trick_in = m.nap_in = 99
    m.do_trick()
    m.show = 0
    poses = [m.step(0.05, 50, -9, 9, 11) for _ in range(round(SHOW / 0.05) - 2)]
    assert poses[0].up > 1 and all(p.up == 0 for p in poses[8:])
