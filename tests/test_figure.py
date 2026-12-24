import pytest
from PIL import Image, ImageChops, ImageFilter

from peddy import art, figure
from peddy.motion import TRICKS

PETS = art.catalog((art.BUILT_IN,))


def different(a, b):
    return sum(ImageChops.difference(a.convert("RGB"), b.convert("RGB")).convert("L").histogram()[24:])


@pytest.mark.parametrize("name", PETS)
def test_every_built_in_pet_has_all_its_drawings(name):
    f = figure.Figure(PETS[name], 60, 42)
    assert f.framed and len(f.cells) in (12, 16) and name in TRICKS
    seen = [f.picture("move", k / 8) for k in range(8)] + [f.picture(look) for look in ("sleep", "held", "trick")]
    assert max(different(seen[0], s) for s in seen[1:8]) > 40
    assert min(different(seen[0], s) for s in seen[8:]) > 100


@pytest.mark.parametrize("dot", [0, 2])
@pytest.mark.parametrize("name", PETS)
def test_nothing_is_cut_off_at_the_edge(name, dot):
    f = figure.Figure(PETS[name], 60, 42, dot=dot)
    for lean in range(0, 360, 45):
        for look, phase in (("move", 0), ("move", 0.5), ("held", 0), ("trick", 0)):
            box = f.picture(look, phase, lean=lean).getchannel("A").getbbox()
            assert min(box[0], box[1], f.side - box[2], f.side - box[3]) >= 0


def test_the_drawings_of_one_round_lie_on_each_other():
    """The body must not jump about: the feet of runners reach the same ground."""
    for name in ("Bonk", "Donut", "Tank"):
        f = figure.Figure(PETS[name], 60, 42)
        low = [f.picture("move", k / 8).getchannel("A").getbbox()[3] for k in range(8)]
        assert max(low) - min(low) <= 7, name


def test_dots_are_square_and_have_hard_edges():
    img = figure.Figure(PETS["Mochi"], 60, 42, dot=2).picture()
    assert set(img.getchannel("A").tobytes()) == {0, 255}
    assert img.tobytes() == img.resize((img.width // 2, img.height // 2), Image.NEAREST).resize(img.size, Image.NEAREST).tobytes()


def test_colours_change_the_main_colour_only():
    pet = PETS["Manto"]
    plain = art.load(pet)
    for name, hue in figure.COLOURS.items():
        got = figure.main_hue(figure.recolour(plain, hue)) * 360 / 256
        assert min(abs(got - hue), 360 - abs(got - hue)) < 8, name
    assert figure.recolour(plain, None) is plain
    grey = Image.new("RGBA", (9, 9), (120, 120, 120, 255))
    assert figure.recolour(grey, 200).getpixel((4, 4)) == (120, 120, 120, 255)


def test_a_picture_of_your_own_is_drawn_as_a_whole(tmp_path):
    img = Image.new("RGBA", (100, 80))
    img.paste((200, 40, 40, 255), (10, 10, 90, 70))
    img.save(tmp_path / "run-말.png")
    f = figure.Figure(art.catalog((tmp_path,))["말"], 56, 36)
    assert (f.width, f.height) == (48, 36)
    assert f.picture("move", 0).tobytes() == f.picture("sleep", 0.5).tobytes()


def own_sheet(folder, columns, rows):
    """A pet of your own whose drawings are blocks, each of another height."""
    (folder / "frames").mkdir()
    sheet = Image.new("RGBA", (340 * columns, 340 * rows))
    for n in range(columns * rows):
        x, y = n % columns * 340, n // columns * 340
        sheet.paste((200, 40, 40, 255), (x + 100, y + 200 - 2 * n, x + 240, y + 300))
    sheet.save(folder / "frames" / "hop-젤리.png")
    sheet.crop((100, 200, 240, 300)).save(folder / "hop-젤리.png")
    return art.catalog((folder,))["젤리"]


def test_drawings_of_your_own_move_and_each_further_row_is_a_trick(tmp_path):
    f = figure.Figure(own_sheet(tmp_path, 16, 3), 60, 42)
    assert f.framed and len(f.cells) == 16 and len(f.shows) == 2
    assert f.picture("move", 0).tobytes() != f.picture("move", 0.5).tobytes()
    drawn = [f.drawing(f"show{r}", k / 16) for r in (0, 1) for k in range(16)]
    assert all(a is b for a, b in zip(drawn, f.shows[0] + f.shows[1])) and f.drawing("show1", 1.0) is f.shows[1][15]


def test_a_sheet_of_the_wrong_size_is_refused(tmp_path):
    with pytest.raises(ValueError):
        figure.Figure(own_sheet(tmp_path, 5, 1), 60, 42)


@pytest.mark.parametrize("name", PETS)
def test_turning_round_keeps_its_body_and_has_no_jump(name):
    f = figure.Figure(PETS[name], 60, 42)
    if f.turns:     # these have drawings for it
        looks = {f.picture("stand", 0, k / 10).tobytes() for k in range(11)}
        assert len(looks) == 4
        return
    wide = lambda face: (lambda b: b[2] - b[0])(f.picture("stand", 0, face).getbbox())
    assert min(wide(k / 10) for k in range(-10, 11)) > 0.5 * wide(1)      # never thin like paper
    front = f.picture("stand", 0, 0)
    mirrored = front.transpose(Image.FLIP_LEFT_RIGHT)
    assert max(b for _, b in ImageChops.difference(front, mirrored).getextrema()) <= 3   # the same on both sides


@pytest.mark.parametrize("name", PETS)
def test_the_outline_is_dark_in_every_drawing(name):
    """No light rim round a pet, but for the black cat, which would be lost on a dark taskbar without its lilac one."""
    row = Image.open(figure.FRAMES / f"{PETS[name].path.stem}.png").convert("RGBA")
    for n in range(row.width // figure.CELL):
        cell = row.crop((n * figure.CELL, 0, (n + 1) * figure.CELL, figure.CELL))
        solid = cell.getchannel("A").point(lambda v: 255 * (v > 200))
        edge = ImageChops.subtract(solid, solid.filter(ImageFilter.MinFilter(5)))
        counts = cell.convert("L").histogram(edge)
        light = sum(counts[150:]) / sum(counts)
        assert light > 0.5 if name == "Inky" else light < 0.35, (n, light)
