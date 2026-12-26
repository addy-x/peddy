"""How the pet looks at any moment: the right drawing, turned, squeezed, in its colour, smooth or in dots.

Each built-in pet has a row of drawings in peddy/frames, made by packaging/make_pets.py, Hugo's by packaging/make_hugo.py; Lime's came
finished. These two have four more rows for their tricks. A picture of your own is one
drawing; it hops, leans, breathes and does its trick as a whole. With a sheet of drawings in the folder frames beside it,
under the same name, it moves like a built-in one. That sheet may have more rows, each a trick of 16 drawings.
A second sheet, with "-moves" after the name, may give any number of drawings for one round of moving, for a smoother one.
Hugo also has one with "-shows": its tricks with more drawings, in as many rows as it has tricks (packaging/make_hugo.py).
All but Hugo and Lime have two newer tricks in the folder tricks, beside the one that is a single drawing (packaging/make_tricks.py).
A pet in an outfit has another row for it, with every drawing at the same place (packaging/make_outfits.py), and Hugo and Lime
all of their sheets (packaging/make_hugo_outfits.py, packaging/make_lime_outfits.py).
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from itertools import zip_longest
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageStat

from . import art

FRAMES = Path(__file__).parent / "frames"
CELL, GROUND = 340, 300       # size of one drawing in the row, and where the ground is in it
ROUND = 8                     # the first drawings: one round of running or flying
SLEEP, HELD, TRICK = (8, 9), 10, 11
TURN = (12, 13, 14, 15)       # only the newer pets: standing, and in three steps to the front
STAND = {"Bonk": 1, "Donut": 1, "Tank": 1}   # the drawing with its feet on the ground
BEATS = {"Manto": 1.1, "Twirl": 2.4, "Mochi": 3.0, "Bloop": 0.8, "Echo": 0.8, "Zip": 1.0}   # rounds a second of the wings
# how wide a pet is from the front, of its width from the side; the round ones hardly change
THICK = {"Twirl": 0.94, "Mochi": 0.88, "Bonk": 0.88, "Manto": 0.8}
MELT = 0.3                   # while it turns, below this both sides show through each other
SHOWN = 16                    # drawings in a row for a trick
OTHER = 20                    # a hue this far from that of the body, of 256, is another colour
PASTEL = 105, 250             # how strong and how bright a picked colour is, of 255
DOT = 2                       # how large a dot is, at 100 % scaling
# picked colour -> hue in degrees that the pet's main colour gets
COLOURS = {"빨강": 2, "주황": 26, "노랑": 46, "초록": 130, "하늘": 190, "파랑": 218, "보라": 270, "분홍": 332}


def main_hue(img: Image.Image) -> int:
    """0 to 255: the hue most of the coloured part has."""
    h, s, v = img.convert("RGB").convert("HSV").split()
    solid = ImageChops.multiply(img.getchannel("A").point(lambda x: 255 * (x > 200)), v.point(lambda x: 255 * (x > 90)))
    mask = ImageChops.multiply(s.point(lambda x: 255 * (x > 70)), solid)
    if ImageStat.Stat(mask).sum[0] < 0.05 * ImageStat.Stat(solid).sum[0]:       # a pale one, like Hugo
        mask = ImageChops.multiply(s.point(lambda x: 255 * (x > 35)), solid)
    counts = h.histogram(mask)
    near = [sum(counts[(i + d) % 256] for d in range(-6, 7)) for i in range(256)]
    return near.index(max(near))


def slope(start: float, end: float) -> list[int]:
    """A table for `point`: 0 up to `start`, 255 from `end`, and evenly between; the other way round if `end` is lower."""
    return [round(255 * min(1.0, max(0.0, (x - start) / (end - start)))) for x in range(256)]


def bent(at: float, to: float) -> list[int]:
    """A table for `point` that turns `at` into `to` and keeps 0, 255 and the order."""
    return [round(x * to / at if x <= at else to + (x - at) * (255 - to) / (255 - at)) for x in range(256)]


@dataclass(frozen=True)
class Body:
    """The colour of the pet's body, each 0 to 255. `plain`: it is black, white or grey."""
    hue: int             # of a white one: the tint of its white
    strong: float
    bright: float
    plain: bool


def body_of(img: Image.Image) -> Body:
    h, s, v = img.convert("RGB").convert("HSV").split()
    solid = img.getchannel("A").point(slope(199, 200))
    coloured = ImageChops.multiply(ImageChops.multiply(s.point(slope(35, 36)), v.point(slope(90, 91))), solid)
    if ImageStat.Stat(coloured).sum[0] < 0.3 * ImageStat.Stat(solid).sum[0]:
        most = ImageStat.Stat(v, solid).median[0]          # outlines are few: this is the body
        return Body(ImageStat.Stat(h, solid).median[0], 0, min(250, max(40, most)), True)
    hue = main_hue(img)
    near = ImageChops.multiply(coloured, h.point(lambda x: 255 * (abs((x - hue + 128) % 256 - 128) < OTHER)))
    mask = near if near.getbbox() else solid
    return Body(hue, *(min(250, max(30, ImageStat.Stat(c, mask).median[0])) for c in (s, v)), False)


def recolour(img: Image.Image, degrees: float | None, body: Body | None = None, cloth: Image.Image | None = None) -> Image.Image:
    """The body gets this hue in a pastel tone, with its shades kept. Everything of another colour stays as it is: the
    outline, the eyes, a light belly, a beak, a toy. So does what is white in `cloth`."""
    if degrees is None:
        return img
    body = body or body_of(img)
    rgb = img.convert("RGB")
    h, s, v = rgb.convert("HSV").split()
    strong, bright = PASTEL
    bright -= 20 * max(0.0, 1 - abs(degrees - 130) / 50)       # green looks brighter than the others
    if body.plain:
        dark = body.bright < 128
        part = ImageChops.multiply(s.point(slope(75, 50)), v.point(slope(body.bright * (0.45 if dark else 0.86), body.bright * (0.7 if dark else 0.92))))
        if dark:
            part = ImageChops.multiply(part, v.point(slope(body.bright * 2.2, body.bright * 1.7)))
        else:       # white with another tint, like the face of the sheep
            tinted = ImageChops.multiply(s.point(slope(10, 16)), h.point(lambda x: 255 * (abs((x - body.hue + 128) % 256 - 128) > 2 * OTHER)))
            part = ImageChops.subtract(part, tinted)
        s = v.point(lambda x: round(strong * (1 if dark else 1.25 - 0.45 * x / 255)))
    else:
        part = ImageChops.multiply(h.point(lambda x: round(255 * min(1.0, max(0.0, (OTHER - abs((x - body.hue + 128) % 256 - 128)) / 4)))),
                                   s.point(slope(body.strong * 0.3, body.strong * 0.5)))
        part = ImageChops.multiply(part, v.point(slope(body.bright * 0.35, body.bright * 0.55)))
        s = s.point(bent(body.strong, strong))
    if cloth:
        part = ImageChops.subtract(part, cloth)
    painted = Image.merge("HSV", (Image.new("L", img.size, round(degrees * 256 / 360) % 256), s, v.point(bent(body.bright, bright)))).convert("RGB")
    out = Image.composite(painted, rgb, part)
    out.putalpha(img.getchannel("A"))
    return out


def dotted(img: Image.Image, dot: int) -> Image.Image:
    """Like an old game: large square dots, few colours, no soft edges."""
    small = img.resize((max(1, img.width // dot), max(1, img.height // dot)), Image.BOX)
    alpha = small.getchannel("A").point(lambda v: 255 * (v > 110))
    small = small.convert("RGBa").convert("RGBA").convert("RGB").point(lambda v: min(255, round(v / 36) * 36))
    small.putalpha(alpha)
    out = Image.new("RGBA", img.size)
    out.paste(small.resize((small.width * dot, small.height * dot), Image.NEAREST), (0, 0))
    return out


def melted(img: Image.Image, share: float) -> Image.Image:
    """The drawing with this share of its mirror image in it, solid wherever one of the two is: at a half it is the same
    on both sides, like a pet seen from the front, so it can go on as its mirror image without a jump."""
    other = img.transpose(Image.FLIP_LEFT_RIGHT)
    out = Image.blend(img.convert("RGBa"), other.convert("RGBa"), share).convert("RGBA")
    out.putalpha(out.getchannel("A").point(lambda v: min(255, round(v * 1.9))))
    return out


def in_cells(path: Path, mode: str = "RGBA", rows: int = 0) -> list[list[Image.Image]]:
    """The rows of drawings in a file; as many as `rows`, whatever their size, or of the usual size."""
    sheet = Image.open(path).convert(mode)
    side = sheet.height // rows if rows else CELL
    return [[sheet.crop((x, y, x + side, y + side)) for x in range(0, sheet.width - side + 1, side)]
            for y in range(0, sheet.height - side + 1, side)]


def row_file(pet: art.Pet) -> Path:
    """Its row of drawings, without clothes; one of your own may not have any."""
    ours = {art.BUILT_IN: FRAMES, art.BUILT_IN / "coats": FRAMES / "coats"}
    return ours.get(pet.path.parent, pet.path.parent / "frames") / f"{pet.path.stem}.png"


def clothes_files(pet: art.Pet) -> tuple[Path, Path]:
    """Its row of drawings in the outfit it wears, and where the cloth is in them."""
    folder = art.CLOTHES / pet.wears
    return folder / f"{pet.path.stem}.png", folder / f"{pet.path.stem}-cloth.png"


def tricks_file(pet: art.Pet) -> Path | None:
    """The drawings of its newer tricks, made by packaging/make_tricks.py. What is not the pet in them is in a file beside it."""
    folder = {art.BUILT_IN: FRAMES / "tricks", art.BUILT_IN / "coats": FRAMES / "tricks" / "coats"}.get(pet.path.parent)
    file = folder / f"{pet.path.stem}.png" if folder else None
    return file if file and file.is_file() else None


def hull(img: Image.Image) -> list[tuple[int, int]]:
    """The corners of the shape that a rubber band round the drawing would have."""
    solid, points = img.getchannel("A").point(slope(127, 128)), []
    for y in range(0, img.height, 4):
        if box := solid.crop((0, y, img.width, y + 4)).getbbox():
            points += [(box[0], y + box[1]), (box[2], y + box[1]), (box[0], y + box[3]), (box[2], y + box[3])]
    points = sorted(set(points))

    def half(points: list) -> list:
        out: list = []
        for p in points:
            while len(out) > 1 and (out[-1][0] - out[-2][0]) * (p[1] - out[-2][1]) <= (out[-1][1] - out[-2][1]) * (p[0] - out[-2][0]):
                out.pop()
            out.append(p)
        return out[:-1]
    return half(points) + half(points[::-1])


def cloud(*behind: Image.Image) -> Image.Image:
    """A cloud with stars round it that hides all of these drawings."""
    both = behind[0]
    for img in behind[1:]:
        both = Image.alpha_composite(both, img)
    corners, side, k = hull(both), both.width, 2
    big = Image.new("L", (k * side, k * side))
    draw = ImageDraw.Draw(big)
    draw.polygon([(k * x, k * y) for x, y in corners], fill=255)
    around, step, left = [], 34, 0.0
    for (x0, y0), (x1, y1) in zip(corners, corners[1:] + corners[:1]):      # a puff every `step` pixels along the edge
        long = math.hypot(x1 - x0, y1 - y0)
        while left < long:
            around.append((x0 + (x1 - x0) * left / long, y0 + (y1 - y0) * left / long))
            left += step
        left -= long
    for n, (x, y) in enumerate(around):
        r = 28 if n % 2 else 23
        x, y = (min(side - r - 6, max(r + 6, v)) for v in (x, y))
        draw.ellipse([k * v for v in (x - r, y - r, x + r, y + r)], fill=255)
    puff = big.resize(both.size, Image.LANCZOS)
    out = Image.new("RGBA", both.size, (96, 104, 132))
    out.paste((214, 221, 238), mask=puff)
    out.paste((255, 255, 255), mask=ImageChops.multiply(puff, ImageChops.offset(puff, -7, -9)))
    out.putalpha(puff.filter(ImageFilter.MaxFilter(7)))
    draw = ImageDraw.Draw(out)
    middle = sum(x for x, _ in corners) / len(corners), sum(y for _, y in corners) / len(corners)
    for x, y in around[::3]:        # a few curls in it
        x, y = (0.5 * v + 0.5 * m for v, m in zip((x, y), middle))
        draw.arc((x - 19, y - 17, x + 19, y + 17), 20, 170, fill=(196, 205, 228), width=5)
    for x, y in around[2::max(1, len(around) // 5)]:
        x, y = (min(side - 18, max(18, v)) for v in (x, y))
        star = [(x + math.cos(i * math.tau / 8 - 0.4) * r, y + math.sin(i * math.tau / 8 - 0.4) * r) for i in range(8) for r in (6 if i % 2 else 17,)]
        draw.polygon(star, fill=(255, 214, 82), outline=(150, 104, 30))
    return out


def in_cloud(img: Image.Image, puff: Image.Image, much: float) -> Image.Image:
    """The drawing with the cloud before it, at this share of its size."""
    left, top, right, bottom = puff.getbbox()
    small = puff.crop((left, top, right, bottom)).resize((round((right - left) * much), round((bottom - top) * much)), Image.LANCZOS)
    out = Image.new("RGBA", img.size)
    out.paste(small, (round((left + right - small.width) / 2), round((top + bottom - small.height) / 2)))
    return Image.alpha_composite(img, out)


def undressed(row: list[Image.Image], dressed: Image.Image) -> list[Image.Image]:
    """A trick that is only drawn without clothes: they are gone in a cloud before it, and back in another after it."""
    first, last = cloud(dressed, row[0]), cloud(dressed, row[-1])
    return [in_cloud(dressed, first, 0.6), first, in_cloud(row[0], first, 0.6), *row, in_cloud(row[-1], last, 0.6), last, in_cloud(dressed, last, 0.6)]


def icon(pet: art.Pet, size: int, hue: float | None) -> Image.Image:
    """The pet in its colour and clothes, in the middle of a see-through square."""
    if not pet.wears:
        return recolour(art.icon(pet, size), hue)
    row, cloth = (Image.open(f) for f in clothes_files(pet))
    first = (0, 0, CELL, CELL)
    img = recolour(row.convert("RGBA").crop(first), hue, body_of(art.load(pet)) if hue is not None else None, cloth.convert("L").crop(first))
    return art.framed(img.crop(img.getbbox()), size)


class Figure:
    """`width` and `height` are of the pet as it stands."""

    def __init__(self, pet: art.Pet, width: int, height: int, hue: float | None = None, dot: int = 0) -> None:
        row = row_file(pet)
        self.wears = pet.wears
        own, self.framed, rows, cloth, hat = row.parent, row.is_file(), [], [], 0
        if self.framed:
            rows = in_cells(row)
            if not rows or len(rows[0]) not in (12, 16) or not rows[0][0].getbbox():
                raise ValueError(f"{row}: 12 or 16 drawings of {CELL} x {CELL} in a row are needed")
            cells = rows[0]
            box = cells[0].getbbox()
            w, h, below = box[2] - box[0], GROUND - box[1], CELL - GROUND
        else:
            cells = [art.load(pet)]
            (w, h), below = cells[0].size, 0
        body = body_of(cells[0])
        if pet.wears:       # as large as without clothes, and with the same body to be coloured
            drawings, masks = clothes_files(pet)
            own, dressed = drawings.parent, in_cells(drawings)
            cells, cloth = dressed[0], in_cells(masks, "L") if hue is not None else []
            hat = max(0, box[1] - min(c.getbbox()[1] for c in cells[:ROUND]))
            if len(dressed) == len(rows):       # its tricks too
                rows = dressed
        more, moves = own / f"{pet.path.stem}-moves.png", []
        if self.framed and more.is_file():
            moves = in_cells(more)[0]
        shows, finer = [r for r in rows[1:] if len(r) == SHOWN], own / f"{pet.path.stem}-shows.png"
        fine = bool(shows) and finer.is_file()
        if fine:
            shows = in_cells(finer, rows=len(shows))
        # where the cloth is in all of those
        masks, moves_cloth = cloth[1:] if len(cloth) == len(rows) else [], ()
        if cloth and moves:
            moves_cloth = in_cells(own / f"{pet.path.stem}-moves-cloth.png", "L")[0]
        if cloth and fine:
            masks = in_cells(own / f"{pet.path.stem}-shows-cloth.png", "L", len(shows))
        newer = tricks_file(pet)
        self.newer = bool(newer)                     # these come beside the trick that it had before
        self.turns = len(cells) > TURN[-1]            # it has drawings of itself turning round
        scale = min(width / w, height / h)
        self.width, self.height = round(w * scale), round(h * scale)
        self.below = below * scale                   # from the ground to the bottom edge of a drawing
        self.hat = round(hat * scale)                # how far its clothes reach over its head
        size = max(1, round(cells[0].width * scale)), max(1, round(cells[0].height * scale))
        ready = lambda drawings, cloth=(): [recolour(c, hue, body, m).resize(size, Image.LANCZOS)
                                            for c, m in zip_longest(drawings, cloth)]
        self.cells = ready(cells, cloth[0] if cloth else ())
        self.shows = [ready(r, m or ()) for r, m in zip_longest(shows, masks)]
        if newer:
            stand = TURN[0] if self.turns and not pet.flies else STAND.get(pet.name, 0)
            worn = recolour(cells[stand], hue, body, cloth[0][stand] if cloth else None)
            props = in_cells(newer.with_name(f"{newer.stem}-props.png"), "L") if hue is not None else []
            for row, masks in zip_longest(in_cells(newer), props):
                row = [recolour(c, hue, body, m) for c, m in zip_longest(row, masks or ())]
                self.shows.append([c.resize(size, Image.LANCZOS) for c in (undressed(row, worn) if pet.wears else row)])
        self.moves = ready(moves, moves_cloth) if moves else self.cells[:ROUND]
        self.dot, self.thick = dot, THICK.get(pet.name, 0.62)
        self.beat, self.stand = BEATS.get(pet.name, 2), TURN[0] if self.turns else STAND.get(pet.name, 0) if self.framed else 0
        # of a square in which the pet fits however it is turned
        self.side = 2 * math.ceil(math.hypot(size[0], size[1] if self.framed else self.height) * 0.56) + 2
        if dot:
            self.side += -self.side % (2 * dot)

    def drawing(self, look: str, phase: float) -> Image.Image:
        """`look`: 'move', 'stand', 'sleep', 'held', 'trick' or 'show' and its number; `phase` 0 to 1 of a round (of a breath in sleep)."""
        if not self.framed:
            return self.cells[0]
        if look.startswith("show"):
            show = self.shows[int(look[4:])]
            return show[min(len(show) - 1, int(phase * len(show)))]
        if look == "move":
            return self.moves[int(phase * len(self.moves)) % len(self.moves)]
        n = {"stand": self.stand, "held": HELD, "trick": TRICK, "sleep": SLEEP[int(phase * 2) % 2]}[look]
        return self.cells[n]

    def picture(self, look: str = "move", phase: float = 0, face: float = 1, lean: int = 0, high: float = 1) -> Image.Image:
        """The square, with the middle of the standing pet in its middle. `high` squeezes it down to its feet."""
        img, side = self.drawing(look, phase), abs(face)
        if self.turns and look in ("move", "stand") and side < 0.85:
            img, side = self.cells[TURN[1 if side > 0.55 else 2 if side > 0.2 else 3]], 1
        wide = (self.thick + (1 - self.thick) * math.sin(side * math.pi / 2)) * (1 + (1 - high) * 0.5)
        if wide != 1 or high != 1:
            img = img.resize((max(1, round(img.width * wide)), max(1, round(img.height * high))), Image.LANCZOS)
        n = self.side
        out = Image.new("RGBA", (n, n))
        out.paste(img, (round((n - img.width) / 2), round((n + self.height) / 2 + self.below * high - img.height)))
        if side < MELT:
            out = melted(out, 0.5 - side / MELT / 2)
        if lean:
            out = out.rotate(lean, Image.BICUBIC)
        if face < 0:
            out = out.transpose(Image.FLIP_LEFT_RIGHT)
        return dotted(out, self.dot) if self.dot else out
