"""Lime's accessories: a hat, a flower or a pair of antlers for each outfit, put on every drawing of it.

  .venv/Scripts/python.exe packaging/make_lime_outfits.py FOLDER [set ...]

FOLDER is docs/winter-art of the branch winter-art. Its lime-accessories.png has 4 x 4 drawings, all in the same pose with
one accessory each (SETS), that Gemini drew over base/lime-accessories-base.png. Lime is a slime and has no fixed head, but its
two eyes are in every drawing (lime_eyes.json): they say where the head is, how it is tilted and how large it is.
"""
import json
import math
import sys
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter

from make_hugo_outfits import changed
from make_outfits import bright, cut_clothes, nudged, without_star

from peddy import art, figure

SETS = ("newyear", "hanbok", "school", "blossom", "carnation", "rain", "beach", "summer",
        "chuseok", "halloween", "autumn", "pepero", "santa", "rudolph")       # in the order of the sheet
ON_FACE = {"summer": 0.2, "rudolph": -0.15}      # these have something on the face too, from this far over the eyes, in distances between them
SIDE, SCALE, MIDDLE, GROUND = 512, 1.95, 256, 478       # of a drawing in the sheet: its size, how large, and where Lime stands
CELL = figure.CELL
POSE = 4, 0                                 # the drawing that the sheet was made of
HEADSTAND = {(4, n) for n in range(2, 8)}   # its head is on the ground: it balances the hat on its feet
EYES = json.loads(Path(__file__).with_name("lime_eyes.json").read_text())       # the rows of drawings, then the round of crawling
ROUND = len(EYES) - 1                       # the row of the latter


class Head:
    """Where the head is in a drawing: the middle between the eyes, which way is up, how far apart the eyes are, how far it is
    from there to the top, how wide the head is above the eyes, and how far its middle is to the side."""

    def __init__(self, cell: Image.Image, eyes: list[float], key: tuple[int, int]) -> None:
        self.cell, (x0, y0, x1, y1) = cell, eyes
        self.mid, self.apart = ((x0 + x1) / 2, (y0 + y1) / 2), math.hypot(x1 - x0, y1 - y0)
        solid = bright(cell.getchannel("A"), 128)
        ImageDraw.floodfill(solid, tuple(round(v) for v in self.mid), 100)
        self.body = solid.point(lambda v: 255 * (v == 100))      # without what lies or flies beside it
        self.inside = self.body.load()
        angle = math.atan2(y1 - y0, x1 - x0)                     # 0 when upright; up is left of the way from eye to eye
        sums = self.body.resize((68, 68)).load()
        spots = [(x * 5 + 2, y * 5 + 2) for x in range(68) for y in range(68) if sums[x, y] > 128]
        middle = [sum(p[i] for p in spots) / len(spots) for i in (0, 1)]
        rolls = key[0] == 3 or key in HEADSTAND or key == (0, 11)
        if rolls and math.sin(angle) * (self.mid[0] - middle[0]) - math.cos(angle) * (self.mid[1] - middle[1]) < 0:
            angle += math.pi             # in a ball: the eyes are nearer to the top of the head than to the rest
        self.angle = math.remainder(angle, math.tau)
        self.measure()

    def way(self) -> tuple[float, float]:
        return math.sin(self.angle), -math.cos(self.angle)

    def reach(self, x: float, y: float, dx: float, dy: float) -> float:
        t = 0.0
        while 0 <= x + dx * t < CELL and 0 <= y + dy * t < CELL and self.inside[int(x + dx * t), int(y + dy * t)]:
            t += 0.5
        return t

    def measure(self) -> None:
        ux, uy = self.way()
        self.top = self.reach(*self.mid, ux, uy)
        x, y = self.mid[0] + ux * self.top * 0.45, self.mid[1] + uy * self.top * 0.45
        right, left = self.reach(x, y, -uy, ux), self.reach(x, y, uy, -ux)
        self.wide, self.aside = right + left, (right - left) / 2

    def size(self) -> float:
        return min(max(self.wide * 1.02, 2.0 * self.apart), 2.75 * self.apart, 92)

    def seat(self) -> tuple[float, float]:
        """Where the middle of the lower edge of a hat goes."""
        ux, uy = self.way()
        side = max(-6, min(6, self.aside))
        return self.mid[0] + ux * self.top * 0.42 - uy * side, self.mid[1] + uy * self.top * 0.42 + ux * side


def without_dots(mask: Image.Image) -> Image.Image:
    """Without loose dots."""
    return ImageChops.multiply(mask, mask.filter(ImageFilter.MinFilter(7)).filter(ImageFilter.MaxFilter(19)))


def evened(heads: list[Head]) -> None:
    """Along the round of crawling everything moves evenly."""
    n, share = len(heads), (1, 4, 6, 4, 1)
    def even(values: list[float]) -> list[float]:
        return [sum(values[(i + j - 2) % n] * share[j] for j in range(5)) / 16 for i in range(n)]
    for name in ("angle", "apart", "top", "wide", "aside"):
        for head, v in zip(heads, even([getattr(h, name) for h in heads])):
            setattr(head, name, v)
    for head, *mid in zip(heads, even([h.mid[0] for h in heads]), even([h.mid[1] for h in heads])):
        head.mid = tuple(mid)


def moved(img: Image.Image, start: tuple[float, float], at: tuple[float, float], angle: float, wide: float, tall: float) -> Image.Image:
    """An accessory in the sheet, `start` in it at `at` in the drawing, turned and made smaller. The picture has room below."""
    co, si = math.cos(angle), math.sin(angle)
    a, b, d, e = co / wide, si / wide, -si / tall, co / tall
    return img.transform((CELL, CELL + 80), Image.AFFINE, (a, b, start[0] - a * at[0] - b * at[1], d, e, start[1] - d * at[0] - e * at[1]), Image.BICUBIC)


def in_sheet(p: tuple[float, float]) -> tuple[float, float]:
    return MIDDLE + (p[0] - 170) * SCALE, GROUND + (p[1] - 300) * SCALE


def worn(key: tuple[int, int], head: Head, first: Head, hat: Image.Image, on_face: Image.Image | None) -> tuple[Image.Image, Image.Image]:
    """The drawing with the accessory, and where that is in it."""
    if key in HEADSTAND:
        box = head.body.getbbox()
        feet = head.body.crop((0, box[1], CELL, box[1] + 14)).getbbox()
        at, angle, wide, tall = ((feet[0] + feet[2]) / 2, box[1] + 7), 0.0, 62, 1.0
    else:
        at, angle, wide, tall = head.seat(), head.angle, head.size(), min(1.0, max(0.78, 0.5 + 0.5 * head.top / 34))
    scale = wide / first.size() / SCALE
    layer = moved(hat, in_sheet(first.seat()), at, angle, scale, scale * tall)
    if on_face:
        scale = head.apart / first.apart / SCALE
        layer.alpha_composite(moved(on_face, in_sheet(first.mid), head.mid, head.angle, scale, scale))
    out = Image.new("RGBA", layer.size)
    out.paste(head.cell)
    out.alpha_composite(layer)
    beside = head.cell.copy()              # what it juggles with is before the hat
    beside.putalpha(ImageChops.multiply(beside.getchannel("A"), ImageChops.invert(head.body.filter(ImageFilter.MaxFilter(7)))))
    out.alpha_composite(beside)
    mask = bright(layer.getchannel("A"), 100)
    low = bright(layer.getchannel("A"), 60).getbbox()[3] - figure.GROUND - 2
    up = max(0, low)                      # when it rolls over its hat, that lifts it
    return out.crop((0, up, CELL, CELL + up)), mask.crop((0, up, CELL, CELL + up))


def main() -> None:
    folder, only = Path(sys.argv[1]), sys.argv[2:]
    rows = [r[:len(e)] for r, e in zip(figure.in_cells(figure.FRAMES / "crawl-Lime.png") + figure.in_cells(figure.FRAMES / "crawl-Lime-moves.png"), EYES)]
    heads = [[Head(c, e, (y, x)) for x, (c, e) in enumerate(zip(r, eyes))] for y, (r, eyes) in enumerate(zip(rows, EYES))]
    first = Head(rows[POSE[0]][POSE[1]], EYES[POSE[0]][POSE[1]], POSE)
    evened(heads[ROUND])
    sheet = cut_clothes(without_star(Image.open(folder / "lime-accessories.png").convert("RGB")), 0)
    base = cut_clothes(Image.open(folder / "base" / "lime-accessories-base.png").convert("RGB"), 0)
    for n, key in enumerate(SETS):
        if only and key not in only:
            continue
        box = (n % 4 * SIDE, n // 4 * SIDE, (n % 4 + 1) * SIDE, (n // 4 + 1) * SIDE)
        drawn, plain = sheet.crop(box), base.crop(box)
        drawn = nudged(drawn, plain)
        there = changed(drawn, plain)
        there = without_dots(there)
        hat, on_face = drawn.copy(), None
        if key in ON_FACE:
            (x, y), d = in_sheet(first.mid), first.apart * SCALE
            face = Image.new("L", there.size)
            ImageDraw.Draw(face).rectangle((x - 1.3 * d, y - ON_FACE[key] * d, x + 1.3 * d, y + 1.5 * d), fill=255)
            on_face = drawn.copy()
            on_face.putalpha(ImageChops.multiply(drawn.getchannel("A"), without_dots(ImageChops.multiply(there, face))))
            there = ImageChops.subtract(there, face)
        hat.putalpha(ImageChops.multiply(drawn.getchannel("A"), there))
        out = art.CLOTHES / key
        out.mkdir(parents=True, exist_ok=True)
        done = [[worn((y, x), h, first, hat, on_face) for x, h in enumerate(r)] for y, r in enumerate(heads)]
        for end, part in (("", done[:ROUND]), ("-moves", done[ROUND:])):
            size = len(part[0]) * CELL, len(part) * CELL
            img, mask = Image.new("RGBA", size), Image.new("L", size)
            for y, r in enumerate(part):
                for x, (c, m) in enumerate(r):
                    img.paste(c, (x * CELL, y * CELL))
                    mask.paste(m, (x * CELL, y * CELL))
            img.quantize(255, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE).save(out / f"crawl-Lime{end}.png", optimize=True)
            mask.convert("1", dither=Image.Dither.NONE).save(out / f"crawl-Lime{end}-cloth.png", optimize=True)
        print(key, "Lime")


if __name__ == "__main__":
    main()
