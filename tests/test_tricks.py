"""The newer tricks: two rows of drawings for each pet, beside the trick it had before."""
import random
from types import SimpleNamespace

import pytest
from PIL import ImageChops

from peddy import art, figure, pet
from peddy.motion import GROUNDED, RISING, SHOW, TRICKS, Motion

PETS = art.catalog((art.BUILT_IN,))
NEW = [n for n, p in PETS.items() if figure.tricks_file(p)]
LOOKS = [PETS[n] for n in NEW] + [art.coated(PETS["Inky"], c) for c in art.COATS["Inky"]]      # each pet, and Inky in every coat


def test_all_but_hugo_and_lime_have_them():
    assert len(NEW) == 16 and set(PETS) - set(NEW) == {"Hugo", "Lime"}


@pytest.mark.parametrize("one", LOOKS, ids=lambda p: p.path.stem)
def test_drawings(one):
    rows = figure.in_cells(figure.tricks_file(one))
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
    cat = art.coated(PETS["Inky"], coat)
    bare, black = figure.Figure(cat, 60, 42), figure.Figure(PETS["Inky"], 60, 42)
    assert [len(r) for r in bare.shows] == [16, 16] and bare.shows[0][5].tobytes() != black.shows[0][5].tobytes()
    assert [len(r) for r in figure.Figure(art.dressed(cat, "산타"), 60, 42).shows] == [22, 22]


def test_the_old_trick_stays_one_of_three():
    m = Motion(False, 0, TRICKS["Coco"], rng=random.Random(1), shows=2, newer=True)
    seen = set()
    for _ in range(40):
        m.trick_u = None
        m.do_trick()
        seen.add(m.step(0.3, 0, -9, 9, 11).look)
    assert seen == {"trick", "show0", "show1"}


def test_a_flyer_comes_down_to_the_soil():
    m = Motion(True, 0, TRICKS["Twirl"], shows=2, newer=True, grounded=GROUNDED["Twirl"], rng=random.Random(1))
    m.pause = m.trick_in = m.nap_in = 99
    m.do_trick()
    m.show = 0
    poses = [m.step(0.05, 50, -9, 9, 11) for _ in range(round(SHOW / 0.05) - 2)]
    assert poses[0].up > 1 and all(p.up == 0 for p in poses[8:])


def solid(img, least=128):
    return img.getchannel("A").point(lambda v: 255 * (v >= least))


@pytest.mark.parametrize("one", LOOKS, ids=lambda p: p.path.stem)
def test_the_cloud_hides_every_outfit(one):
    """When the clothes go or come back nothing of the pet can be seen, neither with them nor without."""
    row = figure.in_cells(figure.tricks_file(one))[0]
    for name in art.OUTFITS:
        worn = art.dressed(one, name)
        assert worn is not one, name
        cells = figure.in_cells(figure.clothes_files(worn)[0])[0]
        dressed = cells[figure.TURN[0] if len(cells) > figure.TURN[-1] and not one.flies else figure.STAND.get(one.name, 0)]
        for bare in (row[0], row[-1]):
            puff = figure.cloud(dressed, bare)
            for img in (dressed, bare):
                assert not ImageChops.subtract(solid(img), solid(puff, 250)).getbbox(), name
            n, alpha = figure.CELL, solid(puff)
            for edge in ((0, 0, n, 1), (0, n - 1, n, n), (0, 0, 1, n), (n - 1, 0, n, n)):       # round, not cut off flat
                assert alpha.crop(edge).histogram()[255] < n / 5, (name, edge)


@pytest.mark.parametrize("size", pet.GROWN)
@pytest.mark.parametrize("one", LOOKS, ids=lambda p: p.path.stem)
def test_no_trick_is_cut_off_at_any_size(one, size):
    k = pet.GROWN[size]
    fig = figure.Figure(art.dressed(one, "산타"), round(60 * k), round(42 * k))
    for n, row in enumerate(fig.shows):
        for i, cell in enumerate(row):
            for face in (1, -1):
                img = fig.picture(f"show{n}", (i + 0.5) / len(row), face)
                assert img.size == (fig.side, fig.side)
                assert sum(img.getchannel("A").histogram()[1:]) == sum(cell.getchannel("A").histogram()[1:]), (n, i)


@pytest.mark.parametrize("name", ["Pip", "Tank", "Echo", "Inky"])
def test_a_picked_colour_leaves_the_props_alone(name):
    first = figure.in_cells(figure.row_file(PETS[name]))[0][0]
    body, file, changed = figure.body_of(first), figure.tricks_file(PETS[name]), 0
    for row, masks in zip(figure.in_cells(file), figure.in_cells(file.with_name(f"{file.stem}-props.png"), "L")):
        for cell, mask in zip(row, masks):
            out = figure.recolour(cell, 332, body, mask)
            far = ImageChops.difference(out.convert("RGB"), cell.convert("RGB")).convert("L")
            assert ImageChops.multiply(far, mask.point(lambda v: 255 * (v == 255))).getextrema()[1] == 0
            changed += far.getextrema()[1] > 20
    assert changed == 32      # the pet itself gets the colour in every drawing


def a_window(monkeypatch, name="Coco", outfit="산타"):
    """A pet's window without a screen."""
    monkeypatch.setattr(pet, "Sprite", lambda top, w, h: SimpleNamespace(w=w, h=h, close=lambda: None))
    app = SimpleNamespace(s=1.0, px=round, items=[], sleeping=False, wears=outfit, picked=1, colour=None)
    app.size, app.hue, app.dots, app.stays_at = lambda: app.picked, lambda: app.colour, lambda: False, lambda: None
    app.pace, app.dressed = lambda what: 1.0, lambda p: art.dressed(p, app.wears)
    w = pet.PetWindow.__new__(pet.PetWindow)
    w.app, w.pet, w.sprite, w.top, w.grown = app, PETS[name], None, SimpleNamespace(geometry=lambda size: None), 1
    w.bubble = w.card = w.held = w.space = None
    w.sink, w.sleepy, w.news = 5, False, []
    w.dress(w.figure_in(None))
    w.sprite = pet.Sprite(None, w.side, w.side)
    w.track = SimpleNamespace(length=2000, nearest=lambda x, y: x, at=lambda t: (t, 700, SimpleNamespace(area=(0, 0, 2000, 700))))
    w.motion = Motion(PETS[name].flies, 600, TRICKS[name], rng=random.Random(2), shows=len(w.figure.shows), newer=True,
                      grounded=GROUNDED.get(name, ()), rising=RISING.get(name, ()))
    w.teach()
    return w


def to_the_middle(w):
    """It is in a newer trick now, without its clothes."""
    w.motion.do_trick()
    w.motion.show = 1
    while w.motion.trick_u is not None and w.motion.trick_u < 0.5:
        pose = w.live(0.02)[2]
    assert pose.look == "show1" and w.figure.drawing(pose.look, pose.phase) is w.figure.shows[1][int(pose.phase * 22)]


def in_clothes(w, pose):
    """What is drawn is one of its drawings with clothes, not one of a newer trick."""
    assert not pose.look.startswith("show")
    assert any(w.figure.drawing(pose.look, pose.phase) is c for c in w.figure.cells)
    assert w.figure.wears == w.app.dressed(w.pet).wears


def rest_of(w, seconds=4.0):
    """The poses until the trick is over."""
    poses = []
    while w.motion.trick_u is not None:
        poses.append(w.live(0.02)[2])
        assert len(poses) * 0.02 < seconds
    return poses


def test_the_trick_ends_in_clothes(monkeypatch):
    w = a_window(monkeypatch)
    to_the_middle(w)
    shown = [p for p in rest_of(w) if p.look == "show1"]
    assert int(shown[-1].phase * 22) == 21        # the clothes come back behind the last cloud
    in_clothes(w, w.live(0.02)[2])


def test_taken_in_the_middle_of_a_trick(monkeypatch):
    w = a_window(monkeypatch)
    to_the_middle(w)
    in_clothes(w, w.motion.hang(0.02, 0))
    w.motion.drop(600, 0, 0)
    in_clothes(w, w.live(0.02)[2])


@pytest.mark.parametrize("why", ["bubble", "sleep"])
def test_a_bubble_or_sleep_lets_the_trick_finish(monkeypatch, why):
    w = a_window(monkeypatch)
    to_the_middle(w)
    if why == "bubble":
        w.bubble = object()
    else:
        w.app.sleeping = True
    rest_of(w)
    for _ in range(100):
        pose = w.live(0.02)[2]
        in_clothes(w, pose)
    assert (pose.look == "sleep") == (why == "sleep")


@pytest.mark.parametrize("what, over", [({"wears": "루돌프"}, False), ({"wears": None}, True), ({"picked": 3}, False), ({"colour": 218}, False)],
                         ids=["outfit", "no clothes", "size", "colour"])
def test_changed_in_the_middle_of_a_trick(monkeypatch, what, over):
    w = a_window(monkeypatch)
    to_the_middle(w)
    vars(w.app).update(what)
    w.resize()
    assert (w.motion.trick_u is None) == over        # one more in clouds goes on, one without them starts anew
    rest_of(w)
    in_clothes(w, w.live(0.02)[2])
    w.motion.do_trick()
    w.motion.show = 0
    assert w.live(0.02)[2].look == "show0"


def test_a_trick_is_as_fast_in_clothes_as_without():
    took = {}
    for drawings in (16, 22):
        m = Motion(False, 0, TRICKS["Coco"], shows=2, newer=True)
        m.learn(2, True, drawings)
        m.do_trick()
        m.show, steps = 0, 0
        while m.trick_u is not None:
            m.step(0.01, 0, -9, 9, 11)
            steps += 1
        took[drawings] = steps / drawings
    assert took[16] == pytest.approx(took[22], abs=0.1)
