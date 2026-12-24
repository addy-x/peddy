"""How the pet looks at any moment: the right drawing, turned, squeezed, in its colour, smooth or in dots.

Each built-in pet has a row of drawings in peddy/frames, made by packaging/make_pets.py. A picture of your own is one
drawing; it hops, leans, breathes and does its trick as a whole. With a sheet of drawings in the folder frames beside it,
under the same name, it moves like a built-in one. That sheet may have more rows, each a trick of 16 drawings.
"""
from __future__ import annotations

import math
from pathlib import Path

from PIL import Image, ImageChops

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
DOT = 2                       # how large a dot is, at 100 % scaling
# picked colour -> hue in degrees that the pet's main colour gets
COLOURS = {"빨강": 2, "주황": 26, "노랑": 46, "초록": 130, "하늘": 190, "파랑": 218, "보라": 270, "분홍": 332}


def main_hue(img: Image.Image) -> int:
    """0 to 255: the hue most of the coloured part has."""
    h, s, v = img.convert("RGB").convert("HSV").split()
    mask = ImageChops.multiply(s.point(lambda x: 255 * (x > 70)), v.point(lambda x: 255 * (x > 90)))
    mask = ImageChops.multiply(mask, img.getchannel("A").point(lambda x: 255 * (x > 200)))
    counts = h.histogram(mask)
    near = [sum(counts[(i + d) % 256] for d in range(-6, 7)) for i in range(256)]
    return near.index(max(near))


def recolour(img: Image.Image, degrees: float | None, main: int | None = None) -> Image.Image:
    """The main colour gets this hue and the others move along; black, white and grey stay."""
    if degrees is None:
        return img
    move = round(degrees * 256 / 360) - (main_hue(img) if main is None else main)
    h, s, v = img.convert("RGB").convert("HSV").split()
    out = Image.merge("HSV", (h.point(lambda x: (x + move) % 256), s, v)).convert("RGB")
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


class Figure:
    """`width` and `height` are of the pet as it stands."""

    def __init__(self, pet: art.Pet, width: int, height: int, hue: float | None = None, dot: int = 0) -> None:
        row = (FRAMES if pet.path.parent == art.BUILT_IN else pet.path.parent / "frames") / f"{pet.path.stem}.png"
        self.framed, rows = row.is_file(), []
        if self.framed:
            sheet = Image.open(row).convert("RGBA")
            rows = [[sheet.crop((n * CELL, y, (n + 1) * CELL, y + CELL)) for n in range(sheet.width // CELL)]
                    for y in range(0, sheet.height - CELL + 1, CELL)]
            if not rows or len(rows[0]) not in (12, 16) or not rows[0][0].getbbox():
                raise ValueError(f"{row}: 12 or 16 drawings of {CELL} x {CELL} in a row are needed")
            cells = rows[0]
            box = cells[0].getbbox()
            w, h, below = box[2] - box[0], GROUND - box[1], CELL - GROUND
        else:
            cells = [art.load(pet)]
            (w, h), below = cells[0].size, 0
        self.turns = len(cells) > TURN[-1]            # it has drawings of itself turning round
        scale = min(width / w, height / h)
        self.width, self.height = round(w * scale), round(h * scale)
        self.below = below * scale                   # from the ground to the bottom edge of a drawing
        main = main_hue(cells[0])
        size = max(1, round(cells[0].width * scale)), max(1, round(cells[0].height * scale))
        ready = lambda drawings: [recolour(c, hue, main).resize(size, Image.LANCZOS) for c in drawings]
        self.cells, self.shows = ready(cells), [ready(r) for r in rows[1:] if len(r) == SHOWN]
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
            return self.shows[int(look[4:])][min(SHOWN - 1, int(phase * SHOWN))]
        n = {"stand": self.stand, "held": HELD, "trick": TRICK, "sleep": SLEEP[int(phase * 2) % 2]}.get(look)
        return self.cells[int(phase * ROUND) % ROUND if n is None else n]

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
