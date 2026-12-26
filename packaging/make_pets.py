"""Make the app's pictures from the motion sheets in design/pet-motion, which stay as they are.

  .venv/Scripts/python.exe packaging/make_pets.py [sheet ...]

A sheet has 4 x 3 drawings on plain magenta or green: 8 of one round of running or flying, two of sleeping, one held
by the mouse, one for the trick. A 4 x 4 one also has 4 that turn from the side to the front. They become one row in peddy/frames, all at the same place, and the first one is
the pet's picture in peddy/pets.

Hugo and Lime are not made here: make_hugo.py makes Hugo, and Lime's pictures came finished. This leaves everything alone that is not in PETS.
"""
import sys
from pathlib import Path

from PIL import Image, ImageChops, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from peddy import art, figure  # noqa: E402

# sheet -> (picture, {dark colour: lighter one}). The dark ones got lost on a dark background
PETS = {
    "bean": ("run-Bonk", {}),
    "snail": ("run-Donut", {(32, 104, 124): (70, 168, 200)}),
    "boot": ("run-Tank", {(40, 58, 112): (104, 134, 214)}),
    "seed": ("fly-Twirl", {}),
    "ray": ("fly-Manto", {}),
    "moth": ("fly-Mochi", {}),
    "bloop": ("fly-Bloop", {}),
    "echo": ("fly-Echo", {}),
    "zip": ("fly-Zip", {}),
    "lotl": ("run-Lotl", {}),
    "maple": ("run-Maple", {}),
    "nimbus": ("run-Nimbus", {}),
    "pip": ("run-Pip", {}),
    "yuzu": ("run-Yuzu", {}),
    "inky": ("run-Inky", {}),
    "coco": ("run-Coco", {}),
    "inky-cheese": ("coats/run-Inky-cheese", {}),
    "inky-mackerel": ("coats/run-Inky-mackerel", {}),
}
LINES = {name: 4 for name in ("bloop", "echo", "zip", "lotl", "maple", "nimbus", "pip", "yuzu", "inky", "coco", "inky-cheese", "inky-mackerel")}
# how much of the background's magenta is a colour of the pet itself: the black cat has a lilac outline
OWN = {"inky": 30}
# drawings with a light part that has no outline: the spinning propeller
BARE = {"seed": (11,)}
INK = (30, 22, 40)


def cutout(img: Image.Image, own: int = 0) -> Image.Image:
    """Without the background, also inside a ring, and without its shine on the edges."""
    r, g, b = img.convert("RGB").split()
    if img.convert("RGB").getpixel((3, 3))[1] > 128:   # green
        much = ImageChops.subtract(g, ImageChops.lighter(r, b))
        g = ImageChops.subtract(g, much)
    else:
        much = ImageChops.subtract(ImageChops.darker(r, b), g).point(lambda v: max(0, v - own))
        r, b = ImageChops.subtract(r, much), ImageChops.subtract(b, much)
    return Image.merge("RGBA", (r, g, b, much.point(lambda v: 255 if v < 50 else max(0, 255 - (v - 50) * 2))))


def lighten(img: Image.Image, colours: dict) -> Image.Image:
    alpha = img.getchannel("A")
    rgb = img.convert("RGB")
    for old, new in colours.items():
        # how close each pixel is to the old colour, fading out so the edges stay soft
        far = ImageChops.difference(rgb, Image.new("RGB", rgb.size, old)).split()
        far = ImageChops.lighter(ImageChops.lighter(far[0], far[1]), far[2])
        near = far.point(lambda v: 255 if v <= 24 else max(0, round(255 * (1 - (v - 24) / 20))))
        rgb.paste(Image.new("RGB", rgb.size, new), mask=near)
    rgb.putalpha(alpha)
    return rgb


def outlined(img: Image.Image, width: int) -> Image.Image:
    """With a dark line round its light parts, behind the drawing, so parts that have one keep it as it is."""
    light = ImageChops.multiply(img.convert("L").point(lambda v: 255 * (v > 150)), img.getchannel("A").point(lambda v: 255 * (v > 128)))
    back = Image.new("RGBA", img.size, INK)
    back.putalpha(light.filter(ImageFilter.GaussianBlur(width)).point(lambda v: min(255, max(0, v - 16) * 14)))
    return Image.alpha_composite(back, img)


def shifted(img: Image.Image, dx: int, dy: int) -> Image.Image:
    out = Image.new("RGBA", img.size)
    out.paste(img, (dx, dy))
    return out


def moved_onto(img: Image.Image, first: Image.Image) -> tuple[int, int]:
    """How to move a drawing so that its body lies on the first one's: the legs and wings differ, the body does not."""
    best = (0, 0)
    for k, reach in ((8, 6), (2, 5)):   # roughly, then finely
        size = first.width // k, first.height // k
        flat = lambda i: Image.alpha_composite(Image.new("RGBA", i.size, (255, 0, 255, 255)), i).convert("RGB").resize(size)
        a, b = flat(first), flat(img)

        def unlike(at) -> int:
            moved = Image.new("RGB", size, (255, 0, 255))
            moved.paste(b, at)
            return sum(i * n for i, n in enumerate(ImageChops.difference(a, moved).convert("L").histogram()))
        x, y = round(best[0] / k), round(best[1] / k)
        at = min(((x + i, y + j) for i in range(-reach, reach + 1) for j in range(-reach, reach + 1)), key=unlike)
        best = at[0] * k, at[1] * k
    return best


def pieces(sheet: Image.Image, lines: int) -> list[Image.Image]:
    """The drawings in 4 columns and this many lines, each alone on an empty sheet. They may reach over the lines between the cells, so what hangs
    together stays together and belongs to the cell its middle is in."""
    k = 4
    small = sheet.getchannel("A").resize((sheet.width // k, sheet.height // k), Image.BOX)
    w, h = small.size
    todo = {i for i, v in enumerate(small.tobytes()) if v > 60}
    masks = [Image.new("L", small.size) for _ in range(4 * lines)]
    while todo:
        group, edge = [], [todo.pop()]
        while edge:
            i = edge.pop()
            group.append(i)
            for j in (i - 1, i + 1, i - w, i + w):
                if j in todo:
                    todo.remove(j)
                    edge.append(j)
        if len(group) < 12:
            continue   # a crumb
        x, y = sum(i % w for i in group) / len(group), sum(i // w for i in group) / len(group)
        mask = masks[min(lines - 1, int(lines * y / h)) * 4 + min(3, int(4 * x / w))]
        for i in group:
            mask.putpixel((i % w, i // w), 255)
    out = []
    for mask in masks:
        one = sheet.copy()
        near = mask.filter(ImageFilter.MaxFilter(3)).resize(sheet.size, Image.NEAREST)
        one.putalpha(ImageChops.multiply(sheet.getchannel("A"), near))
        out.append(one)
    return out


def drawn(sheet: Image.Image, colours: dict, lines: int = 3, bare: tuple = ()) -> list[Image.Image]:
    """The drawings of a sheet without its background, each in the middle of a cell with room round it."""
    alone = pieces(sheet, lines)
    w, h = sheet.width // 4, sheet.height // lines
    big = 2 * w
    cells = []
    for n in range(len(alone)):
        x, y = n % 4 * w, n // 4 * h
        cell = Image.new("RGBA", (big, big))
        cell.paste(alone[n], ((big - w) // 2 - x, (big - h) // 2 - y))
        if colours:
            cell = lighten(cell, colours)
        if n in bare:
            cell = outlined(cell, 3)
        cells.append(cell)
    return cells


def places(cells: list[Image.Image]) -> list[tuple[int, int]]:
    """Where in each drawing the corner of its square in the row is, so that they all stand at the same place."""
    moves = [(0, 0), *(moved_onto(c, cells[0]) for c in cells[1:8])]
    around = cells[0].getbbox()
    middle, feet = (around[0] + around[2]) // 2, max(shifted(c, *by).getbbox()[3] for c, by in zip(cells, moves))
    for cell in cells[8:]:   # lying on the ground, or hanging and turning around the middle
        box = cell.getbbox()
        moves.append((middle - (box[0] + box[2]) // 2, feet - box[3]))
    # the middle of the first drawing and the ground are at a fixed place in each square
    return [(middle - figure.CELL // 2 - dx, feet - figure.GROUND - dy) for dx, dy in moves]


def in_a_row(cells: list[Image.Image], at: list[tuple[int, int]]) -> Image.Image:
    side = figure.CELL
    row = Image.new("RGBA", (len(cells) * side, side))
    for n, (cell, (x, y)) in enumerate(zip(cells, at)):
        box = cell.getbbox()
        assert x <= box[0] and y <= box[1] and box[2] <= x + side and box[3] <= y + side, (n, box, (x, y))
        row.paste(cell.crop((x, y, x + side, y + side)), (n * side, 0))
    return row


def cells_of(source: str) -> list[Image.Image]:
    """The drawings of a sheet in design/pet-motion."""
    sheet = Image.open(ROOT / "design" / "pet-motion" / f"{source}.png")
    return drawn(cutout(sheet, OWN.get(source, 0)), PETS[source][1], LINES.get(source, 3), BARE.get(source, ()))


def main() -> None:
    for folder in (figure.FRAMES, art.BUILT_IN):
        (folder / "coats").mkdir(parents=True, exist_ok=True)
    for source, (name, _) in PETS.items():
        if sys.argv[1:] and source not in sys.argv[1:]:
            continue
        cells = cells_of(source)
        row = in_a_row(cells, places(cells))
        row.quantize(255, method=Image.Quantize.FASTOCTREE).save(figure.FRAMES / f"{name}.png", optimize=True)
        first = row.crop((0, 0, figure.CELL, figure.CELL))
        first.crop(first.getbbox()).save(art.BUILT_IN / f"{name}.png", optimize=True)
        print(name)


if __name__ == "__main__":
    main()
