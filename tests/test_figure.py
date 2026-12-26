from pathlib import Path

import pytest
from PIL import Image, ImageChops, ImageFilter, ImageStat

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


@pytest.mark.parametrize("name", PETS)
def test_a_picked_colour_shows_on_the_body_of_every_pet(name):
    plain = art.load(PETS[name])
    assert figure.recolour(plain, None) is plain
    for colour, hue in figure.COLOURS.items():
        h, s, v = figure.recolour(plain, hue).convert("RGB").convert("HSV").split()
        body = [1 for a, b, c, d in zip(h.tobytes(), s.tobytes(), v.tobytes(), plain.getchannel("A").tobytes())
                if d > 200 and b > 60 and c > 190 and abs((a * 360 / 256 - hue + 180) % 360 - 180) < 8]
        assert len(body) > 0.25 * sum(plain.getchannel("A").histogram()[201:]), (name, colour)


def test_other_colours_than_that_of_the_body_stay():
    img = Image.new("RGBA", (100, 100), (90, 130, 200, 255))
    others = {(10, 10): (250, 240, 220), (40, 10): (250, 190, 60), (70, 10): (20, 20, 30), (10, 60): (255, 255, 255)}
    for (x, y), rgb in others.items():       # a belly, a beak, an outline, an eye
        img.paste((*rgb, 255), (x, y, x + 15, y + 15))
    out = figure.recolour(img, 332)
    assert out.getpixel((50, 50))[0] > 240 and all(out.getpixel((x + 7, y + 7))[:3] == rgb for (x, y), rgb in others.items())


def test_only_the_built_in_cat_has_coats(tmp_path):
    cat = PETS["Inky"]
    assert art.coats(cat) == ("치즈", "고등어") and art.coats(PETS["Manto"]) == () and art.coats(None) == ()
    assert art.coated(cat, "분홍") is cat and art.coated(PETS["Manto"], "치즈") is PETS["Manto"]
    plain = figure.Figure(cat, 60, 42)
    for coat in art.coats(cat):
        f = figure.Figure(art.coated(cat, coat), 60, 42)
        assert f.framed and len(f.cells) == 16 and abs(f.width - plain.width) <= 4
        assert different(art.icon(art.coated(cat, coat), 64), art.icon(cat, 64)) > 200
    (tmp_path / "run-Inky.png").write_bytes(b"x")
    assert art.coats(art.catalog((tmp_path,))["Inky"]) == ()


def test_a_picture_of_your_own_is_drawn_as_a_whole(tmp_path):
    img = Image.new("RGBA", (100, 80))
    img.paste((200, 40, 40, 255), (10, 10, 90, 70))
    img.save(tmp_path / "run-말.png")
    f = figure.Figure(art.catalog((tmp_path,))["말"], 56, 36)
    assert (f.width, f.height) == (48, 36)
    assert f.picture("move", 0).tobytes() == f.picture("sleep", 0.5).tobytes()


def test_hugo_has_four_tricks_that_begin_as_it_stands():
    f = figure.Figure(PETS["Hugo"], 60, 42)
    assert len(f.shows) == 4 and all(len(r) > 3 * figure.SHOWN and all(c.getbbox() for c in r) for r in f.shows)
    assert all(different(r[0], f.cells[f.stand]) < 0.05 * f.width * f.height for r in f.shows)     # each begins as it stands


def test_hugo_walks_without_a_jump_between_two_drawings():
    f = figure.Figure(PETS["Hugo"], 60, 42)
    apart = [ImageStat.Stat(ImageChops.difference(a, b)).mean[3] for a, b in zip(f.moves, f.moves[1:] + f.moves[:1])]
    old = [ImageStat.Stat(ImageChops.difference(a, b)).mean[3] for a, b in zip(f.cells[:8], f.cells[1:8] + f.cells[:1])]
    assert len(f.moves) == 24 and max(apart) < 0.4 * max(old)


def test_lime_has_four_tricks_and_a_smooth_crawl():
    f = figure.Figure(PETS["Lime"], 60, 42)
    assert len(f.shows) == 4 and all(len(r) == figure.SHOWN and all(c.getbbox() for c in r) for r in f.shows)
    assert len(f.moves) == 36


def test_a_pale_pet_gets_the_picked_colour_too():
    looks = {figure.Figure(PETS["Hugo"], 60, 42, hue).drawing("stand", 0).tobytes() for hue in (None, *figure.COLOURS.values())}
    assert len(looks) == 1 + len(figure.COLOURS)


def test_hugo_and_lime_are_not_made_by_the_script():
    script = (Path(__file__).parent.parent / "packaging" / "make_pets.py").read_text("utf-8")
    assert "run-Coco" in script and "run-Hugo" not in script and "crawl-Lime" not in script     # it would write over the finished drawings


def own_sheet(folder, columns, rows):
    """A pet of your own whose drawings are blocks, each of another height."""
    (folder / "frames").mkdir()
    sheet = Image.new("RGBA", (340 * columns, 340 * rows))
    for n in range(columns * rows):
        x, y = n % columns * 340, n // columns * 340
        sheet.paste((200, 40, 40, 255), (x + 100, y + 200 - 2 * n, x + 240, y + 300))
    sheet.save(folder / "frames" / "crawl-젤리.png")
    sheet.crop((100, 200, 240, 300)).save(folder / "crawl-젤리.png")
    return art.catalog((folder,))["젤리"]


def test_drawings_of_your_own_move_and_each_further_row_is_a_trick(tmp_path):
    f = figure.Figure(own_sheet(tmp_path, 16, 3), 60, 42)
    assert f.framed and len(f.cells) == 16 and len(f.shows) == 2
    assert f.picture("move", 0).tobytes() != f.picture("move", 0.5).tobytes()
    drawn = [f.drawing(f"show{r}", k / 16) for r in (0, 1) for k in range(16)]
    assert all(a is b for a, b in zip(drawn, f.shows[0] + f.shows[1])) and f.drawing("show1", 1.0) is f.shows[1][15]


def test_a_second_sheet_gives_more_drawings_for_moving(tmp_path):
    pet = own_sheet(tmp_path, 16, 1)
    assert len(figure.Figure(pet, 60, 42).moves) == figure.ROUND
    sheet = Image.new("RGBA", (340 * 20, 340))
    for n in range(20):
        sheet.paste((200, 40, 40, 255), (n * 340 + 100, 250 - 5 * n, n * 340 + 240, 300))
    sheet.save(tmp_path / "frames" / "crawl-젤리-moves.png")
    f = figure.Figure(pet, 60, 42)
    assert len(f.moves) == 20 and [f.drawing("move", (n + 0.5) / 20) for n in range(20)] == f.moves
    assert list(art.catalog((tmp_path,))) == ["젤리"]


def test_a_sheet_of_the_wrong_size_is_refused(tmp_path):
    with pytest.raises(ValueError):
        figure.Figure(own_sheet(tmp_path, 5, 1), 60, 42)


@pytest.mark.parametrize("name", PETS)
def test_turning_round_keeps_its_body_and_has_no_jump(name):
    f = figure.Figure(PETS[name], 60, 42)
    if f.turns:     # these have drawings for it
        looks = {f.picture("stand", 0, k / 10).tobytes() for k in range(11)}
        assert len(looks) == len({f.cells[n].tobytes() for n in figure.TURN}) >= 3   # two of Hugo's are the same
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


def outfits():
    for pet in PETS.values():
        for coat in (pet, *(art.coated(pet, c) for c in art.coats(pet))):
            for name in art.OUTFITS:
                if art.dressed(coat, name) is not coat:
                    yield pytest.param(coat, art.dressed(coat, name), id=f"{name}-{coat.path.stem}")


@pytest.mark.parametrize("plain, dressed", list(outfits()))
def test_a_pet_in_an_outfit_is_as_large_and_stands_where_it_did(plain, dressed):
    a, b = figure.Figure(plain, 60, 42), figure.Figure(dressed, 60, 42, 130, dot=2)
    c = figure.Figure(dressed, 60, 42)
    assert (a.width, a.height, a.side, len(a.cells)) == (c.width, c.height, c.side, len(c.cells)) and 0 <= c.hat < 0.6 * c.height
    for look, phase in [("move", k / 8) for k in range(8)] + [("sleep", 0), ("held", 0), ("trick", 0)]:
        x, y = a.picture(look, phase), c.picture(look, phase)
        assert different(x, y) > 40
        solid = [i.getchannel("A").point(lambda v: 255 * (v > 128)) for i in (x, y)]
        kept = ImageStat.Stat(ImageChops.multiply(*solid)).sum[0] / ImageStat.Stat(solid[0]).sum[0]
        rolls = look == "trick" and plain.path.stem == "crawl-Lime"        # over its hat, which lifts it
        assert kept > (0.65 if rolls else 0.88), (look, phase)             # the body is where it was
        for f in (b, c):
            for lean in range(0, 360, 90):
                box = f.picture(look, phase, lean=lean).getchannel("A").getbbox()
                assert min(box[0], box[1], f.side - box[2], f.side - box[3]) >= 0


@pytest.mark.parametrize("plain, dressed", list(outfits()))
def test_a_picked_colour_leaves_the_clothes_alone(plain, dressed):
    row, cloth = figure.clothes_files(dressed)
    first, mask = figure.in_cells(row)[0][0], figure.in_cells(cloth, "L")[0][0]
    body = figure.body_of(figure.in_cells(figure.row_file(plain))[0][0])
    painted = ImageChops.difference(first.convert("RGB"), figure.recolour(first, 218, body, mask).convert("RGB")).convert("L")
    painted = painted.point(lambda v: 255 * (v > 0))
    assert not ImageChops.multiply(painted, mask).getbbox() and mask.getbbox()
    assert ImageStat.Stat(painted).sum[0] > 0.1 * ImageStat.Stat(first.getchannel("A")).sum[0]      # and its body has it


def test_no_background_is_left_on_the_clothes():
    for row in art.CLOTHES.glob("*/*.png"):
        if not row.stem.endswith("-cloth"):
            img = Image.open(row).convert("RGBA")
            left = [n for n, (r, g, b, a) in img.getcolors() if a > 128 and (min(r, b) - g > 120 or g - max(r, b) > 120)]
            assert sum(left) < 12, row      # green clothes and purple ones are not that strong


def test_the_icon_shows_the_outfit():
    cat = art.coated(PETS["Inky"], "치즈")
    looks = {figure.icon(p, 64, hue).tobytes() for p in (cat, art.dressed(cat, "산타"), art.dressed(cat, "새해")) for hue in (None, 218)}
    assert len(looks) == 6


def test_your_own_picture_has_no_outfits(tmp_path):
    (tmp_path / "run-Pip.png").write_bytes(b"x")
    own = art.catalog((tmp_path,))["Pip"]
    assert art.dressed(own, "산타") is own and art.dressed(PETS["Pip"], "우주복") is PETS["Pip"]
