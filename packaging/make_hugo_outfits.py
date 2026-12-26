"""Hugo's clothes: the paper doll of make_hugo.py, dressed from one sheet an outfit that Gemini drew over
docs/winter-art/base/hugo-base.png of the branch winter-art.

  .venv/Scripts/python.exe packaging/make_hugo_outfits.py FOLDER [set ...]

FOLDER is docs/winter-art of that branch. The sheet has four drawings: with its arms out and only what the body wears, the
same with only what the head wears, from the front, and standing (that one is only to compare). So every joint takes its own part:
the head its hat and beard, the arms their sleeves, each leg its trousers and shoe.
"""
import sys
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter

import make_hugo as h
from make_outfits import bright, cut_clothes, nudged, without_star

from peddy import art

SIDE, SCALE, MIDDLE, GROUND = 1024, 2.6, 512, 974      # of a drawing in the sheet: its size, pixels for one of Hugo's source, where it stands
OUT = dict(n=(40, 222), f=(302, 222))                  # the hands with the arms out
K = h.K
h.SHOW = 64          # drawings of a trick: fewer than without clothes, to keep the app small
BARE = {n: getattr(h, n) for n in ("head", "torso", "leg", "fleg", "skin", "BL", "DK", "INK")}      # without clothes


def undress() -> None:
    for n, v in BARE.items():
        setattr(h, n, v)
    for things in (h.SLEEVE, h.ONHEAD, h.HEM, h.FRONT):
        things.clear()


def sheet_of(folder: Path, key: str) -> Path | None:
    return next((p for p in (folder / "motion" / key / "hugo.png", *folder.glob(f"monthly/[0-9][0-9]-{key}/hugo.png")) if p.is_file()), None)


def changed(img: Image.Image, plain: Image.Image) -> Image.Image:
    """White where a drawing is not like the one without clothes, nor like a pixel beside it."""
    flat = lambda i: Image.alpha_composite(Image.new("RGBA", i.size, (0, 255, 0, 255)), i).convert("RGB")
    a, b, least = flat(img), flat(plain), None
    for dx in (-2, 0, 2):
        for dy in (-2, 0, 2):
            r, g, blue = ImageChops.difference(a, ImageChops.offset(b, dx, dy)).split()
            far = ImageChops.add(ImageChops.add(r, g), blue)
            least = ImageChops.darker(least, far) if least else far
    mask = bright(least, 60).filter(ImageFilter.MedianFilter(5))
    mask = mask.filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.MinFilter(7))      # with the lines around it, and without holes
    return ImageChops.multiply(mask, bright(img.getchannel("A"), 0))


def hide(img: Image.Image) -> Image.Image:
    """White where a drawing has the colours of Hugo's skin."""
    r, g, b = img.convert("RGB").split()
    near = lambda a, c, lo, hi: ImageChops.subtract(a, c, 1, 128).point(lambda v: 255 * (lo <= v - 128 <= hi))
    blue = ImageChops.multiply(near(b, r, 18, 56), ImageChops.multiply(near(g, r, 4, 34), near(b, g, 6, 34)))
    belly = ImageChops.multiply(near(r, b, 0, 20), near(r, g, -2, 12))
    return ImageChops.multiply(ImageChops.lighter(blue, belly), r.point(lambda v: 255 * (60 <= v <= 212)))


def as_source(cell: Image.Image, above: int = 0) -> Image.Image:
    """A drawing of the sheet at the size and place of the doll, with some room above."""
    f = K / SCALE
    small = cell.convert("RGBa").resize((round(SIDE * f),) * 2, Image.LANCZOS).convert("RGBA")
    out = Image.new("RGBA", (h.src.width, h.src.height + above * K))
    out.paste(small, (round((171 - MIDDLE / SCALE) * K), round((351 - GROUND / SCALE + above) * K)))
    return out


def low(img: Image.Image, above: int, crown: int = 70, top: int = 4) -> Image.Image:
    """What reaches out of the picture is pressed together over the crown of the head."""
    box = img.getbbox()
    out = img.crop((0, above * K, img.width, img.height))
    if box and box[1] < (above + top) * K:
        part = img.crop((0, box[1], img.width, (above + crown) * K))
        out.paste((0, 0, 0, 0), (0, 0, img.width, crown * K))
        out.paste(part.resize((img.width, (crown - top) * K), Image.LANCZOS), (0, top * K))
    return out


def only(img: Image.Image, mask: Image.Image) -> Image.Image:
    out = img.copy()
    out.putalpha(ImageChops.multiply(img.getchannel("A"), mask))
    return out


def along(img: Image.Image, mask: Image.Image, shoulder: tuple, hand: tuple, bend: int) -> list[tuple]:
    """The colour of the sleeve and how much wider than the arm it is, at 61 places from the shoulder to the hand, and
    whether it is cloth there."""
    path = h.middle(shoulder, hand, bend)
    seen, on, solid = img.load(), mask.load(), img.getchannel("A").load()
    out = []
    for k, (x, y) in enumerate(path):
        (x0, y0), (x1, y1) = path[max(0, k - 1)], path[min(60, k + 1)]
        n = max(1e-6, ((x1 - x0) ** 2 + (y1 - y0) ** 2) ** .5)
        ax, ay = -(y1 - y0) / n, (x1 - x0) / n
        at = lambda t: (min(img.width - 1, max(0, round((x + ax * t) * K))), min(img.height - 1, max(0, round((y + ay * t) * K))))
        line = [at(t / 2) for t in range(-14, 15)]
        cols = sorted((seen[p][:3] for p in line), key=sum)
        wide = 0.0
        for way in (-1, 1):
            t = 0
            while t < 30 and solid[at(way * t)] > 128:
                t += .5
            wide += t / 2
        r = h.mix(15, 13, k / 60) + 2.3
        out.append([cols[len(cols) * 3 // 5], min(7.0, max(0.0, wide - r - .7)), sum(on[p] > 128 for p in line) > len(line) / 2])
    return [(c, w if is_cloth else 0, is_cloth) for c, w, is_cloth in out]


class Wear:
    """The parts of an outfit, and the same parts in white where they are cloth and in black where they are Hugo."""

    def __init__(self, path: Path) -> None:
        sheet = cut_clothes(without_star(Image.open(path).convert("RGB")), 0)
        sheet = sheet.resize((2 * SIDE,) * 2, Image.LANCZOS)      # smaller where two outfits were drawn at once
        body, head, front = (sheet.crop((x * SIDE, y * SIDE, (x + 1) * SIDE, (y + 1) * SIDE)) for x, y in ((0, 0), (1, 0), (0, 1)))
        plain = h.doll(OUT)
        body = nudged(as_source(body), plain)
        above = 30
        tall = Image.new("RGBA", (plain.width, plain.height + above * K))
        tall.paste(plain, (0, above * K))
        head = nudged(as_source(head, above), tall)
        on = changed(body, plain)
        hat = changed(head, tall)
        keep = Image.new("L", hat.size)
        ImageDraw.Draw(keep).polygon([(v * K, (w + above) * K) for v, w in ((40, -30), (300, -30), (300, 160), (262, 196), (236, 246), (110, 246), (84, 196), (40, 160))], fill=255)
        hat = ImageChops.multiply(hat, keep)
        body_part = Image.new("L", hat.size)              # Gemini drew the bare body a little differently: that is no beard
        ImageDraw.Draw(body_part).rectangle((0, (187 + above) * K, hat.width, hat.height), fill=255)
        bare = ImageChops.multiply(ImageChops.multiply(hide(head), body_part).filter(ImageFilter.MaxFilter(9)), body_part)
        hat = ImageChops.subtract(hat, bare)
        hat = ImageChops.multiply(hat, hat.filter(ImageFilter.MinFilter(11)).filter(ImageFilter.MaxFilter(19)))      # nor are loose lines
        self.hat = low(only(head, hat), above)
        arms = Image.new("RGBA", plain.size)
        h.limb(arms, h.SHN, OUT["n"], 1, h.BL)
        h.limb(arms, h.SHF, OUT["f"], -1, h.DK)
        arms = bright(arms.getchannel("A"), 60).filter(ImageFilter.MaxFilter(2 * 7 * K + 1))
        ImageDraw.Draw(arms).rectangle((119 * K, 0, 222 * K, arms.height), fill=0)
        far = bright(h.torso.getchannel("A"), 200)            # its far shoulder is before the arm
        ImageDraw.Draw(far).rectangle((0, 0, 221 * K, far.height), fill=0)
        arms = ImageChops.subtract(arms, far)
        cloth = ImageChops.subtract(on, hide(body).filter(ImageFilter.MedianFilter(5)))       # its hands are drawn a little differently too
        self.sleeves = dict(near=along(body, cloth, h.SHN, OUT["n"], 1), far=along(body, cloth, h.SHF, OUT["f"], -1))
        legs = Image.new("L", plain.size)
        ImageDraw.Draw(legs).polygon([(v * K, w * K) for v, w in ((104, 300), (240, 296), (240, 360), (104, 360))], fill=255)
        legs = ImageChops.subtract(legs, bright(h.torso.getchannel("A"), 60).filter(ImageFilter.MaxFilter(3)))     # the belly hangs over them
        rest = ImageChops.subtract(ImageChops.subtract(on, arms), legs)
        rest = ImageChops.multiply(rest, rest.filter(ImageFilter.MinFilter(7)).filter(ImageFilter.MaxFilter(13)))    # no loose dots
        self.torso = h.torso.copy()
        self.torso.alpha_composite(only(body, rest))
        above_hip = Image.new("L", plain.size)
        ImageDraw.Draw(above_hip).rectangle((0, 0, plain.width, 296 * K), fill=255)
        self.hem = only(body, ImageChops.multiply(rest, above_hip))
        colour = body.getpixel((145 * K, 300 * K))[:3] if on.getpixel((145 * K, 300 * K)) else h.near
        self.leg = h.make_leg(body, colour, True, ((106, 296), (122, 293), (172, 297), (171.5, 320), (171, 343), (175, 347), (175, 358), (106, 358)))
        self.on, self.rest, self.colour = on, rest, colour
        f = 237 / 291 / SCALE
        small = front.convert("RGBa").resize((round(SIDE * f),) * 2, Image.LANCZOS).convert("RGBA")
        self.front = Image.new("RGBA", (340, 340))
        self.front.paste(small, (round(170 - MIDDLE * f), round(300 - GROUND * f)))

    def put_on(self, mask: bool = False) -> None:
        def paint(img: Image.Image, white: Image.Image | None) -> Image.Image:
            if not mask:
                return img
            out = Image.new("RGBA", img.size, (0, 0, 0, 255))
            if white:
                out.paste((255, 255, 255, 255), mask=white)
            out.putalpha(img.getchannel("A"))
            return out
        everywhere = Image.new("L", self.hat.size, 255)
        h.torso, h.leg = paint(self.torso, self.rest), paint(self.leg, self.leg_cloth())
        h.fleg = h.leg if mask else h.dark(self.leg)
        h.HEM[:], h.ONHEAD[:] = [paint(self.hem, everywhere)], [paint(self.hat, everywhere)]
        tone = lambda c, on: ((255,) * 3 if on else (0,) * 3) if mask else c
        for side, places in self.sleeves.items():
            h.SLEEVE[side] = [(tone(c, on), w) for c, w, on in places]
        h.FRONT[:] = [paint(self.front, self.front_cloth())]
        if mask:
            h.head, h.skin, h.BL, h.DK, h.INK = paint(h.head, None), (0, 0, 0), (0, 0, 0), (1, 1, 1), (0, 0, 0)

    def leg_cloth(self) -> Image.Image:
        hip = Image.new("L", self.on.size)
        if self.colour != h.near:
            ImageDraw.Draw(hip).ellipse([v * K for v in (122, 275, 173, 320)], fill=255)
        return ImageChops.lighter(self.on, hip)

    def front_cloth(self) -> Image.Image:
        plain = h.seen_from_front(301 - h.cell(h.doll({})).getbbox()[1])
        return changed(self.front, plain)


def dress(path: Path, mask: bool) -> None:
    undress()
    Wear(path).put_on(mask)


def main() -> None:
    folder, only_these = Path(sys.argv[1]), sys.argv[2:]
    for outfit in art.OUTFITS.values():
        path = sheet_of(folder, outfit.key)
        if path and (not only_these or outfit.key in only_these):
            make(path, art.CLOTHES / outfit.key)


def make(path: Path, out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    wear = Wear(path)
    for mask in (False, True):
        wear.put_on(mask)
        first, walk, shows = h.drawings(dress, path, mask)
        for end, img in (("", h.sheet([first], 340)), ("-moves", h.sheet([walk], 340)), ("-shows", h.sheet(shows, h.SMALL))):
            if mask:
                r, g, b, a = img.split()
                white = ImageChops.multiply(bright(ImageChops.darker(ImageChops.darker(r, g), b), 150), bright(a, 0))
                white.convert("1", dither=Image.Dither.NONE).save(out / f"run-Hugo{end}-cloth.png", optimize=True)
            else:
                img.quantize(255, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE).save(out / f"run-Hugo{end}.png", optimize=True)
        undress()
    print(out.name, "Hugo")


if __name__ == "__main__":
    main()
