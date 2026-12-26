"""Make the newer tricks, two rows of drawings for each pet, from the sheets that Gemini drew.

  .venv/Scripts/python.exe packaging/make_tricks.py FOLDER [pet ...]

FOLDER is docs/winter-art/tricks of the branch winter-art: a sheet <pet>-<trick>.png has 4 x 4 drawings on plain magenta or
green. This needs numpy as well (pip install numpy). A pet's tricks become peddy/frames/tricks/<picture>.png, and what in
them is not the pet itself, like a ball or leaves, becomes <picture>-props.png, so that a picked colour leaves that alone.
The drawings have no clothes: figure.undressed takes them off in a cloud.
"""
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter

from make_outfits import with_light, without_star
from make_pets import OWN, PETS

from peddy import figure

OUT = figure.FRAMES / "tricks"
CELL, BIG, SHOWN = figure.CELL, 512, figure.SHOWN      # a drawing in the row, one in the sheet, and how many there are
# name in the sheets -> its sheet in design/pet-motion
SOURCES = {"bloop": "bloop", "bonk": "bean", "coco": "coco", "donut": "snail", "echo": "echo", "inky": "inky",
           "inky-cheese": "inky-cheese", "inky-mackerel": "inky-mackerel", "lotl": "lotl", "manto": "ray", "maple": "maple",
           "mochi": "moth", "nimbus": "nimbus", "pip": "pip", "tank": "boot", "twirl": "seed", "yuzu": "yuzu", "zip": "zip"}
# how large a pet is in the row, of its size in the sheet, so that it is as large as in its other drawings
SCALE = {"bonk": 0.607, "coco": 0.499, "donut": 0.504, "inky": 0.499, "inky-cheese": 0.499, "inky-mackerel": 0.499, "lotl": 0.501,
         "mochi": 0.536, "nimbus": 0.499, "tank": 0.488, "zip": 0.498,
         "manto-bubble": 0.499, "manto-leap": 0.512, "twirl-sprout": 0.516, "twirl-water": 0.615, "yuzu-bath": 0.54}
BOXES = "inky-box", "inky-cheese-box", "inky-mackerel-box"
LARGER = {name: {1: 1.3, 2: 1.15, 13: 1.12, 14: 1.22} for name in BOXES}    # the cat was drawn smaller beside the box
APART = {"mochi-dust": (494, 512), "mochi-lamp": (495, 512), "tank-ball": (503, 512), "tank-bone": (504, 512),
         "twirl-water": (487, 480), "twirl-sprout": (467, 512)}     # how far the drawings are apart, where that is not BIG
RIM = "inky-cheese-box", "inky-cheese-yarn", "inky-mackerel-box"      # sheets with a white line round everything
SOFT = "mochi-dust", "bloop-glow", "echo-rainbow", "yuzu-bath"        # with light or steam that is half see-through
OTHER = {"bloop-juggle", "echo-ball", "echo-rainbow", "lotl-bath", "lotl-dipper", "manto-bubble", "manto-leap", "maple-leaves",
         "nimbus-rain", "pip-fish"}       # what is not the pet has colours there that the pet has not
GLOW = {1: (18, 50), 2: (30, 62), 3: (34, 66), 4: (38, 70), 13: (18, 50)}      # Bloop's light: solid up to here, gone from there
ACORNS = json.loads(Path(__file__).with_name("trick_props.json").read_text())      # outlines: they have the colour of Zip's fur


def pet_of(sheet: str) -> str:
    return sheet.rsplit("-", 1)[0]


def as_mask(img: Image.Image) -> np.ndarray:
    return np.asarray(img) > 127


def filtered(mask: np.ndarray, how) -> np.ndarray:
    return as_mask(Image.fromarray((mask * 255).astype("uint8")).filter(how))


def grown(mask: np.ndarray, n: int) -> np.ndarray:
    return filtered(mask, ImageFilter.MaxFilter(n))


def shrunk(mask: np.ndarray, n: int) -> np.ndarray:
    return filtered(mask, ImageFilter.MinFilter(n))


def closed(mask: np.ndarray, out: int, back: int) -> np.ndarray:
    return shrunk(grown(mask, out), back)


def pieces(mask: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """The number of the piece each pixel is in, 0 for none, and how large each piece is, 0 for that of none."""
    h, w = mask.shape
    numbers, n = np.zeros((h, w), int), 0
    for at in zip(*np.nonzero(mask)):
        if numbers[at]:
            continue
        n += 1
        todo = [at]
        numbers[at] = n
        while todo:
            y, x = todo.pop()
            for i, j in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)):
                if 0 <= i < h and 0 <= j < w and mask[i, j] and not numbers[i, j]:
                    numbers[i, j] = n
                    todo.append((i, j))
    sizes = np.bincount(numbers.ravel(), minlength=2)
    sizes[0] = 0
    return numbers, sizes


def only(img: Image.Image, mask: np.ndarray) -> Image.Image:
    out = img.copy()
    out.putalpha(Image.fromarray((np.asarray(img.getchannel("A")) * mask).astype("uint8")))
    return out


def seen(img: Image.Image) -> np.ndarray:
    return np.asarray(img.getchannel("A")) > 30


def in_two(img: Image.Image) -> tuple[Image.Image, Image.Image]:
    """The largest piece, and all the others."""
    numbers, sizes = pieces(seen(img))
    return only(img, numbers == sizes.argmax()), only(img, numbers != sizes.argmax())


def bare(name: str) -> list[Image.Image]:
    """The pet's usual drawings."""
    return figure.in_cells(figure.FRAMES / f"{PETS[SOURCES[name]][0]}.png")[0]


# ---- from the sheet to a row ---------------------------------------------------------------------

def without_background(sheet: Image.Image, own: int, soft: bool, gold: bool) -> Image.Image:
    """Like make_pets.cutout, but light, water and steam stay as see-through as they were drawn. `gold`: glitter."""
    a = np.asarray(sheet).astype(float)
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    green = sheet.getpixel((3, 3))[1] > 128
    much = np.clip((g - np.maximum(r, b)) if green else np.minimum(r, b) - g - own, 0, 255)
    most = np.median(np.concatenate([much[:30].ravel(), much[-30:].ravel()])) - 14
    alpha = np.clip(1 - (much - 36) / (most - 36), 0, 1)
    ground = np.array([0, 255, 0] if green else [255, 0, 255], float)
    out = np.clip((a - (1 - alpha[..., None]) * ground) / np.maximum(alpha[..., None], 0.02), 0, 255)
    shine = np.clip(much, 0, 36)
    if green:
        out[..., 1] = np.where(alpha < 1, np.minimum(out[..., 1], np.maximum(out[..., 0], out[..., 2])), out[..., 1] - shine)
    else:
        extra = np.where(alpha < 1, np.maximum(0, np.minimum(out[..., 0], out[..., 2]) - out[..., 1] - own), shine)
        out[..., 0] -= extra
        out[..., 2] -= extra
    if gold:
        glitter = (much > 30) & (r > 225)
        alpha = np.where(glitter, np.clip((255 - b + g) / 390, 0, 1), alpha)
        out = np.where(glitter[..., None], np.array([255, 212, 92.0]), out)
    alpha = np.where(alpha < (0.07 if gold else 0.04 if soft else 0.1), 0, alpha)
    return Image.fromarray(np.dstack([np.clip(out, 0, 255), alpha * 255]).round().astype("uint8"), "RGBA")


def without_rim(img: Image.Image) -> Image.Image:
    """Without the white line round the drawings: from the outside in, up to the dark outline."""
    a = np.asarray(img).astype(float)
    rgb, alpha = a[..., :3], a[..., 3]
    spread = rgb.max(2) - rgb.min(2)
    light = (alpha < 230) & (rgb.min(2) > 95) | (rgb.min(2) > 140) & (spread < 75)
    gone = alpha < 25
    for _ in range(16):
        gone = gone | (grown(gone, 3) & light)
    edge = gone
    for _ in range(3):
        edge = grown(edge, 3)
    body = np.median(rgb[alpha > 250], 0)
    ink = np.array([62, 30, 22.0] if body[0] - body[2] > 60 else [34, 28, 32.0])
    dark = edge & ~gone & (spread < 90)
    alpha = np.where(gone, 0, np.where(dark, alpha * np.clip((215 - rgb.mean(2)) / (215 - ink.mean()), 0, 1), alpha))
    rgb = np.where(dark[..., None], np.minimum(rgb, ink + 30), rgb)
    return Image.fromarray(np.dstack([rgb, alpha]).round().astype("uint8"), "RGBA")


def alone(sheet: Image.Image, room: int) -> list[Image.Image]:
    """The drawings, each in the middle of a square twice as large. A small piece belongs to the drawing it is nearest to."""
    k, n = 2048 // 256, 64
    numbers, sizes = pieces(np.asarray(sheet.getchannel("A").resize((256, 256), Image.BOX)) > 40)
    spots = {i: np.nonzero(numbers == i) for i in range(1, len(sizes))}
    around = {i: [xs.min(), xs.max(), ys.min(), ys.max()] for i, (ys, xs) in spots.items()}
    owner = {i: min(3, int(ys.mean() / n)) * 4 + min(3, int(xs.mean() / n)) for i, (ys, xs) in spots.items() if len(ys) > 600}
    boxes = {cell: list(around[i]) for i, cell in owner.items()}
    todo = [i for i in spots if i not in owner and sizes[i] >= 2]

    def gap(i: int, cell: int) -> int:
        a, b = around[i], boxes[cell]
        return max(0, a[0] - b[1], b[0] - a[1]) + max(0, a[2] - b[3], b[2] - a[3])
    while todo:       # the nearest first, so a trail of drops stays together
        _, _, i, cell = min((gap(i, c), -sizes[i], i, c) for i in todo for c in boxes)
        todo.remove(i)
        owner[i] = cell
        a, b = around[i], boxes[cell]
        boxes[cell] = [min(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), max(a[3], b[3])]
    out = []
    for cell in range(SHOWN):
        x, y = cell % 4 * n, cell // 4 * n
        near = np.zeros((256, 256), bool)
        near[max(0, y - 14):y + 78, max(0, x - 26):x + 90] = True
        ours = np.isin(numbers, [i for i, c in owner.items() if c == cell])
        others = np.isin(numbers, [i for i, c in owner.items() if c != cell])
        mask = Image.fromarray(((near & ~others & grown(ours, room)) * 255).astype("uint8")).filter(ImageFilter.MinFilter(3))
        one = sheet.copy()
        one.putalpha(ImageChops.multiply(sheet.getchannel("A"), mask.resize(sheet.size, Image.NEAREST)))
        square = Image.new("RGBA", (2 * BIG, 2 * BIG))
        square.paste(one, (BIG // 2 - x * k, BIG // 2 - y * k))
        out.append(square)
    return out


def shape(img: Image.Image) -> tuple[tuple, np.ndarray]:
    alpha = img.getchannel("A")
    box = alpha.point(figure.slope(128, 129)).getbbox()
    return box, np.asarray(alpha.crop(box).resize((96, 96))) > 128


def row_of(sheet: Path) -> list[Image.Image]:
    """The drawings as large as the pet's usual ones, at the place of the one that the first of them looks like."""
    name = sheet.stem
    pet = pet_of(name)
    source, colours = SOURCES[pet], PETS[SOURCES[pet]][1]
    cut = without_background(without_star(Image.open(sheet).convert("RGB")), OWN.get(source, 0), name in SOFT, name == "mochi-dust")
    if name in RIM:
        cut = without_rim(cut)
    cells = alone(cut, 11 if name == "mochi-dust" else 21 if name in SOFT else 5)
    if colours:
        cells = with_light(cells, colours)
    across, down = APART.get(name, (BIG, BIG))
    pad = 400

    def small(n: int, dx: float = 0, dy: float = 0) -> Image.Image:
        k = SCALE.get(name, SCALE.get(pet, 0.5)) * LARGER.get(name, {}).get(n, 1)
        side = CELL / k
        x = BIG + n % 4 * (across - BIG) - side / 2 - dx / k
        y = BIG // 2 + 490 + n // 4 * (down - BIG) - figure.GROUND / k - dy / k
        wide = Image.new("RGBa", (2 * BIG + 2 * pad, 2 * BIG + 2 * pad))
        wide.paste(cells[n].convert("RGBa"), (pad, pad))
        return wide.resize((CELL, CELL), Image.LANCZOS, box=(x + pad, y + pad, x + side + pad, y + side + pad)).convert("RGBA")
    box, mask = shape(small(0))
    best = (0,)
    for n, usual in enumerate(bare(pet)):
        if n not in (*figure.SLEEP, figure.HELD, figure.TRICK):
            box2, mask2 = shape(usual)
            alike = (mask & mask2).sum() / (mask | mask2).sum()
            best = max(best, (alike, n, (box2[0] + box2[2] - box[0] - box[2]) / 2, box2[3] - box[3]))
    return [small(n, *best[2:]) for n in range(SHOWN)]


# ---- repairs -------------------------------------------------------------------------------------

def mended(name: str, cells: list[Image.Image]) -> list[Image.Image]:
    if name == "manto-bubble":       # two tails
        body = in_two(cells[11])[0]
        for n in (12, 13):
            cells[n] = Image.alpha_composite(body, in_two(cells[n])[1])
    if name == "lotl-bath":          # the tub is too small while Lotl is not in it
        for n in (1, 13, 14):
            body, rest = in_two(cells[n])
            tub, rest = in_two(rest)
            box = tub.getbbox()
            tub = tub.crop(box)
            tub = tub.resize((round(tub.width * 1.4), round(tub.height * 1.4)), Image.LANCZOS)
            behind = Image.new("RGBA", (CELL, CELL))
            behind.paste(tub, (min(box[0] - 4, CELL - 2 - tub.width), box[3] - tub.height + 4))
            cells[n] = Image.alpha_composite(Image.alpha_composite(behind, body), rest)
    if name in ("lotl-bath", "lotl-dipper", "nimbus-rain"):      # seen from the front, unlike what comes after it
        cells[15] = bare(pet_of(name))[figure.TURN[0]]
    if pet_of(name) in ("inky-cheese", "inky-mackerel"):
        cells[15] = cells[0]         # Gemini's mark lies over a paw, and the pose is the same
        for n, cell in enumerate(cells):      # crumbs of the rim
            numbers, sizes = pieces(seen(cell))
            cells[n] = only(cell, ~grown((sizes < 14)[numbers] & (numbers > 0), 3))
    if name.endswith("-yarn"):       # a smudge on the ground
        numbers, sizes = pieces(seen(cells[6]))
        flat = [i for i in range(1, len(sizes)) if sizes[i] < 400 and (ys := np.nonzero(numbers == i)[0]).min() > 280 and np.ptp(ys) < 12]
        cells[6] = only(cells[6], ~grown(np.isin(numbers, flat), 5))
    if pet_of(name) == "manto":
        cells = [toned(cell, (1, 169, 204), (4, 166, 199)) for cell in cells]
    return cells


def toned(img: Image.Image, old: tuple, new: tuple) -> Image.Image:
    """One colour as in the other drawings, and nearly flat like there: picked colours show the smallest difference in it."""
    a = np.asarray(img).astype(float)
    far = a[..., :3] - old
    near = np.clip(2 - np.abs(far).max(2) / 12, 0, 1)[..., None]
    a[..., :3] = np.clip(a[..., :3] + near * (np.array(new) - old - 0.8 * far), 0, 255)
    return Image.fromarray(a.round().astype("uint8"), "RGBA")


# ---- what is not the pet -------------------------------------------------------------------------

def shades_of(name: str) -> np.ndarray:
    """Which of 32 x 32 x 32 colours the pet has in its usual drawings, or one beside."""
    counts = np.zeros((32, 32, 32), int)
    for cell in bare(name):
        a = np.asarray(cell)
        r, g, b = (a[a[..., 3] > 200][:, :3] // 8).T
        np.add.at(counts, (r, g, b), 1)
    has, out = counts > counts.sum() * 2e-5, np.zeros((32, 32, 32), bool)
    for i in (-1, 0, 1):
        for j in (-1, 0, 1):
            for k in (-1, 0, 1):
                out |= np.roll(has, (i, j, k), (0, 1, 2))
    return out


def box_of_black(cells: list[Image.Image]) -> list[np.ndarray]:
    """Where the box is beside the black cat: that one is easy to tell from it, and the ginger one does the same."""
    out = []
    for cell in cells:
        hue, strong, high = (np.asarray(c).astype(int) for c in cell.convert("RGB").convert("HSV").split())
        out.append(grown(filtered((hue < 30) & (strong > 90) & (high > 100) & seen(cell), ImageFilter.MedianFilter(7)), 7))
    return out


def props_of(name: str, cells: list[Image.Image], cells_of_black: list[Image.Image] | None = None) -> list[Image.Image]:
    """White where a drawing is not the pet itself, as far as a picked colour would change it."""
    own, out = shades_of(pet_of(name)), []
    ys, xs = np.mgrid[0:CELL, 0:CELL]
    like_black = box_of_black(cells_of_black) if cells_of_black else []
    for n, cell in enumerate(cells):
        a = np.asarray(cell)
        rgb, any_, solid = a[..., :3].astype(int), a[..., 3] > 10, a[..., 3] > 200
        hue, strong, high = (np.asarray(c).astype(int) for c in cell.convert("RGB").convert("HSV").split())
        numbers, sizes = pieces(seen(cell))
        mask = any_ & ~grown(numbers == sizes.argmax(), 3)       # what is apart from it
        if name in OTHER:
            r, g, b = np.moveaxis(a[..., :3] // 8, 2, 0)
            other = solid & ~own[r, g, b]
            if name == "nimbus-rain":
                other &= strong > 45
            other = closed(filtered(other, ImageFilter.MedianFilter(5)), 7, 5)
            if name == "maple-leaves":
                other = in_leaves(n, other, any_, xs, ys)
            mask |= other
        if name == "inky-cheese-box":
            board = closed(filtered(solid & (strong < 170) & (strong > 70) & (high > 60), ImageFilter.MedianFilter(5)), 7, 5)
            mask |= board & like_black[n]
        if name == "inky-cheese-yarn":
            mask |= closed(filtered(solid & ((hue < 9) | (hue > 240)) & (strong > 110), ImageFilter.MedianFilter(3)), 5, 3)
        if name in ("mochi-dust", "mochi-lamp") and 0 < n < 15:      # all but the smooth yellow
            smooth = closed(shrunk(solid & (np.abs(rgb - (252, 204, 80)).sum(2) < 60), 3), 3, 3)
            numbers, sizes = pieces(smooth)
            arm = (xs > 185) & (ys > 185) & (ys < 250)
            mask |= any_ & ~closed(((sizes >= 150)[numbers] | arm & (sizes >= 12)[numbers]) & smooth, 15, 9)
        for outline in ACORNS.get(name, {}).get(str(n), []):
            inside = Image.new("L", cell.size)
            ImageDraw.Draw(inside).polygon([tuple(p) for p in outline], fill=255)
            paw = closed(shrunk(np.abs(rgb - (228, 160, 100)).sum(2) < 52, 3), 3, 1)
            mask |= as_mask(inside) & any_ & ~paw
        much = mask * 255.0
        if name == "bloop-glow":
            if n in GLOW:
                full, none = GLOW[n]
                much = np.maximum(much, 255 * np.clip((none - np.hypot(xs - 172, (ys - 172) * 1.1)) / (none - full), 0, 1))
            elif 5 <= n <= 12:
                much[:] = 255
        out.append(Image.fromarray((much * any_).astype("uint8")))
    return out


def in_leaves(n: int, other: np.ndarray, any_: np.ndarray, xs: np.ndarray, ys: np.ndarray) -> np.ndarray:
    """Maple is as orange as the leaves, but where these are is known."""
    if n in (0, 15):
        return np.zeros_like(other)
    if n in (1, 2):
        return any_ & (xs > (212 if n == 1 else 190)) & (ys > 238)
    if n > 10:
        return other & (ys < 165)        # the one on its head
    if n == 7:
        return any_
    pile = closed(other & (ys > 195), 25, 25) & (ys > 195)
    return pile | other & (ys <= 195) | any_ & (ys > 272) & (n > 3) | any_ & (ys > 225) & ((xs < 95) | (xs > 245)) & (n > 3)


def make(folder: Path, name: str) -> str:
    sheets = sorted(f for f in folder.glob(f"{name}-*.png") if pet_of(f.stem) == name)
    assert len(sheets) == 2, sheets
    drawings, masks = Image.new("RGBA", (SHOWN * CELL, 2 * CELL)), Image.new("L", (SHOWN * CELL, 2 * CELL))
    for y, sheet in enumerate(sheets):
        cells = mended(sheet.stem, row_of(sheet))
        black = row_of(folder / "inky-box.png") if sheet.stem == "inky-cheese-box" else None
        for x, (cell, mask) in enumerate(zip(cells, props_of(sheet.stem, cells, black))):
            box = cell.getbbox()
            assert min(box[:2]) >= 0 and max(box[2:]) <= CELL, (sheet.stem, x, box)
            drawings.paste(cell, (x * CELL, y * CELL))
            masks.paste(mask, (x * CELL, y * CELL))
    out = OUT / f"{PETS[SOURCES[name]][0]}.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    drawings.quantize(255, method=Image.Quantize.FASTOCTREE).save(out, optimize=True)
    masks.point(lambda v: round(v / 17) * 17).save(out.with_name(f"{out.stem}-props.png"), optimize=True)
    return f"{name}: {', '.join(s.stem.rsplit('-', 1)[1] for s in sheets)}"


def main() -> None:
    names = [n for n in SOURCES if not sys.argv[2:] or n in sys.argv[2:]]
    with ProcessPoolExecutor() as pool:
        for done in pool.map(make, [Path(sys.argv[1])] * len(names), names):
            print(done)


if __name__ == "__main__":
    main()
