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
BEHIND = {"school", "blossom", "halloween", "carnation"}      # something hangs behind it: a bag, a cape, balloons
WAIST, FAR = 296, 46                                   # from there on trousers belong to the legs; how far the other leg is from the near one
OUT = dict(n=(40, 222), f=(302, 222))                  # the hands with the arms out
K = h.K
h.SHOW = 64          # drawings of a trick: fewer than without clothes, to keep the app small
BARE = {n: getattr(h, n) for n in ("head", "torso", "leg", "fleg", "skin", "BL", "DK", "INK")}      # without clothes


def undress() -> None:
    for n, v in BARE.items():
        setattr(h, n, v)
    for things in (h.SLEEVE, h.ONHEAD, h.HEM, h.BACK, h.FRONT):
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
    shoulder = max((o[0] for o in out[8:21]), key=sum)
    for k in range(12):                       # it has the colour of the sleeve there, not of what lies on it
        out[k][0], out[k][2] = shoulder, out[12][2]
    return [(c if is_cloth else None, w if is_cloth else 0, is_cloth) for c, w, is_cloth in out]


class Wear:
    """The parts of an outfit, and the same parts in white where they are cloth and in black where they are Hugo."""

    def __init__(self, path: Path) -> None:
        key = path.parent.name.split("-")[-1]
        sheet = cut_clothes(without_star(Image.open(path).convert("RGB")), 0)
        sheet = sheet.resize((2 * SIDE,) * 2, Image.LANCZOS)      # smaller where two outfits were drawn at once
        body, head, front, standing = (sheet.crop((x * SIDE, y * SIDE, (x + 1) * SIDE, (y + 1) * SIDE)) for x, y in ((0, 0), (1, 0), (0, 1), (1, 1)))
        plain = h.doll(OUT)
        body = nudged(as_source(body), plain)
        above = 30
        tall = Image.new("RGBA", (plain.width, plain.height + above * K))
        tall.paste(plain, (0, above * K))
        head = nudged(as_source(head, above), tall)
        on = changed(body, plain)
        self.hat = low(only(head, self.on_head(head, changed(head, tall), above)), above)
        belly = bright(h.torso.getchannel("A"), 200)
        arms = ImageChops.subtract(self.arms(plain.size, OUT, 7, 9), self.box(plain.size, 119, 0, 222, 400))
        arms = ImageChops.lighter(arms, self.box(plain.size, 119, 172, 129, 201))      # the line over the sleeve
        arms = ImageChops.subtract(arms, ImageChops.multiply(belly, self.box(plain.size, 222, 0, 336, 400)))      # its far shoulder is before the arm
        cloth = ImageChops.subtract(on, hide(body).filter(ImageFilter.MedianFilter(5)))       # its hands are drawn a little differently too
        self.sleeves = dict(near=along(body, cloth, h.SHN, OUT["n"], 1), far=along(body, cloth, h.SHF, OUT["f"], -1))
        below = self.box(plain.size, 0, WAIST, 336, 378)
        rest = ImageChops.subtract(ImageChops.subtract(on, arms), below)
        rest = ImageChops.multiply(rest, rest.filter(ImageFilter.MinFilter(7)).filter(ImageFilter.MaxFilter(13)))    # no loose dots
        self.back = None
        if key in BEHIND:
            beside = ImageChops.invert(belly.filter(ImageFilter.MaxFilter(2 * 6 * K + 1)))
            self.back = self.behind(body, on, arms, beside, nudged(as_source(standing), h.doll({})), key)
            rest = ImageChops.subtract(rest, beside)
        self.torso = h.torso.copy()
        self.torso.putalpha(ImageChops.subtract(h.torso.getchannel("A"), ImageChops.multiply(below, on)))      # trousers go round each leg
        gap = ImageChops.subtract(ImageChops.multiply(ImageChops.multiply(belly.filter(ImageFilter.MinFilter(11)), arms), self.box(plain.size, 100, 196, 130, 262)), rest)
        smear = body.crop((131 * K, 0, 131 * K + 1, body.height)).resize(body.size)          # the shirt goes on under the near arm
        gap = ImageChops.multiply(gap, on.crop((131 * K, 0, 131 * K + 1, body.height)).resize(body.size))
        self.torso.paste(smear, mask=gap)
        self.torso.alpha_composite(only(body, rest))
        self.rest = ImageChops.lighter(rest, gap)
        self.hem = only(body, rest)
        self.legs = [self.leg(body, on, near, key in BEHIND) for near in (True, False)]
        self.seat = Image.new("RGBA", plain.size)              # seen between the legs when they part
        ImageDraw.Draw(self.seat).ellipse([v * K for v in (145, 272, 199, 305)], fill=(*body.getpixel((186 * K, (WAIST + 2) * K))[:3], 255), outline=(*h.INK, 255), width=4 * K)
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
        everywhere = Image.new("L", self.torso.size, 255)
        h.torso = paint(self.torso, self.rest)
        h.leg, h.fleg = (paint(*leg) for leg in self.legs)
        h.BACK[:] = [paint(i, everywhere) for i in (self.back, self.seat) if i]
        h.HEM[:], h.ONHEAD[:] = [paint(self.hem, everywhere)], [paint(self.hat, everywhere)]
        tone = lambda c, on: (255,) * 3 if mask and on else c
        for side, places in self.sleeves.items():
            h.SLEEVE[side] = [(tone(c, on), w) for c, w, on in places]
        h.FRONT[:] = [paint(self.front, self.front_cloth())]
        if mask:
            h.head, h.skin, h.BL, h.DK, h.INK = paint(h.head, None), (0, 0, 0), (0, 0, 0), (1, 1, 1), (0, 0, 0)

    @staticmethod
    def box(size: tuple[int, int], *corners: float) -> Image.Image:
        out = Image.new("L", size)
        ImageDraw.Draw(out).rectangle([v * K for v in corners], fill=255)
        return out

    @staticmethod
    def arms(size: tuple[int, int], hands: dict, around: int, under: int) -> Image.Image:
        """Where the arms are, with the sleeves that hang from them."""
        img = Image.new("RGBA", size)
        h.limb(img, h.SHN, hands["n"], 1, h.BL)
        h.limb(img, h.SHF, hands["f"], -1, h.DK)
        out = bright(img.getchannel("A"), 60).filter(ImageFilter.MaxFilter(2 * around * K + 1))
        return ImageChops.lighter(out, ImageChops.offset(out, 0, under * K))

    @staticmethod
    def on_head(head: Image.Image, on: Image.Image, above: int) -> Image.Image:
        """What it wears on its head, without what Gemini drew a little differently."""
        keep = Image.new("L", on.size)
        ImageDraw.Draw(keep).polygon([(v * K, (w + above) * K) for v, w in ((40, -30), (300, -30), (300, 160), (262, 196), (236, 246), (110, 246), (84, 196), (40, 160))], fill=255)
        body = Wear.box(on.size, 0, 187 + above, 336, 500)               # its bare body is no beard
        for sides in ((0, 170 + above, 122, 200 + above), (222, 170 + above, 336, 200 + above)):
            body = ImageChops.lighter(body, Wear.box(on.size, *sides))
        bare = ImageChops.multiply(ImageChops.multiply(hide(head), body).filter(ImageFilter.MaxFilter(9)), body)
        eyes = ImageChops.lighter(Wear.box(on.size, 140, 90 + above, 182, 124 + above), Wear.box(on.size, 188, 90 + above, 224, 112 + above))
        r, g, b = head.convert("RGB").split()
        pale = ImageChops.subtract(ImageChops.lighter(ImageChops.lighter(r, g), b), ImageChops.darker(ImageChops.darker(r, g), b)).point(lambda v: 255 * (v < 70))
        on = ImageChops.subtract(ImageChops.subtract(ImageChops.multiply(on, keep), bare), ImageChops.multiply(eyes, pale))
        return ImageChops.multiply(on, on.filter(ImageFilter.MinFilter(11)).filter(ImageFilter.MaxFilter(19)))      # nor are loose lines

    @staticmethod
    def leg(body: Image.Image, on: Image.Image, near: bool, narrow: bool) -> tuple[Image.Image, Image.Image]:
        """A leg with its trousers and shoe, and where they are. It has a round top, so that nothing opens when it swings."""
        split, joint, way = 173, h.HIP if near else (h.HIP[0] + FAR, h.HIP[1]), -1 if near else 1
        edge = (106, 234) if narrow else (60, 280)          # without the cape beside it
        side = Wear.box(body.size, edge[0], WAIST, split, 378) if near else Wear.box(body.size, split, WAIST, edge[1], 378)
        cut, cloth = only(body, side), ImageChops.multiply(on, side)
        if near:                                        # the toes of the other foot
            cut.paste((0, 0, 0, 0), (round(172.3 * K), 340 * K, body.width, body.height))
        y = (WAIST + 3) * K
        row = cut.getchannel("A").crop((0, y, body.width, y + 1)).getbbox()
        reach = max(23, way * ((row[0] if near else row[2]) / K - joint[0])) if row else 23
        size = [v * K for v in (joint[0] - reach, joint[1] - reach, joint[0] + reach, joint[1] + reach)]
        colour = body.getpixel((round((joint[0] + way * reach * .45) * K), y + 2 * K))[:3]
        dressed = on.getpixel((round((joint[0] + way * reach * .45) * K), y + 2 * K)) > 0
        top, where = Image.new("RGBA", body.size), Image.new("L", body.size)
        d = ImageDraw.Draw(top)
        d.ellipse(size, fill=(*h.INK, 255))
        d.ellipse([v + w for v, w in zip(size, (4 * K, 4 * K, -4 * K, -4 * K))], fill=(*colour, 255))
        d.rectangle((joint[0] * K, 0, body.width, body.height) if near else (0, 0, joint[0] * K, body.height), fill=0)
        inner = min(reach, 26)
        d.ellipse([v * K for v in (joint[0] - inner, joint[1] - inner, joint[0] + inner, joint[1] + inner)], fill=(*colour, 255))
        d.rectangle((0, 0, body.width, 266 * K), fill=0)
        d.rectangle((0, (WAIST + 1) * K, body.width, body.height), fill=0)
        if dressed:
            where = bright(top.getchannel("A"), 60)
        top.alpha_composite(cut)
        cloth = ImageChops.lighter(cloth, where)
        return (top, cloth) if near else (ImageChops.offset(top, -FAR * K, 0), ImageChops.offset(cloth, -FAR * K, 0))

    @staticmethod
    def behind(body: Image.Image, on: Image.Image, arms: Image.Image, beside: Image.Image, standing: Image.Image, key: str) -> Image.Image:
        """A cape, a bag or balloons, out of both drawings from the side: the arms hide other parts in each."""
        if key == "carnation":
            place = Wear.box(body.size, 0, 30, 118, 262)
        else:
            place = ImageChops.subtract(Wear.box(body.size, 0, 184, 170, 340), Wear.box(body.size, 106, 262, 170, 340))
        place = ImageChops.multiply(place, beside)
        there = ImageChops.subtract(changed(standing, h.doll({})), Wear.arms(body.size, {n: h.BASE[n] for n in ("n", "f")}, 4, 0))
        close = Wear.arms(body.size, {n: h.BASE[n] for n in ("n", "f")}, 10, 0)
        skin = ImageChops.lighter(hide(standing), ImageChops.multiply(close, hide(standing).filter(ImageFilter.MaxFilter(11)))) if key != "carnation" else ImageChops.multiply(close, hide(standing))
        out = only(standing, ImageChops.multiply(ImageChops.subtract(there, skin), place))
        if key == "carnation":
            return out
        legs = Wear.box(body.size, 106, 262, 233, 340)
        other = only(body, ImageChops.multiply(ImageChops.multiply(ImageChops.subtract(on, arms), beside), ImageChops.subtract(ImageChops.lighter(place, Wear.box(body.size, 210, 184, 336, 340)), legs)))
        small = tuple(v // 4 for v in body.size)                 # what the near arm hides has the most common colour
        solid = ImageChops.lighter(bright(out.getchannel("A"), 60), ImageChops.invert(beside)).resize(small)
        solid = solid.filter(ImageFilter.MaxFilter(25)).filter(ImageFilter.MinFilter(25)).resize(body.size).point(lambda v: 255 * (v > 127))
        solid = ImageChops.multiply(solid, ImageChops.multiply(place, Wear.box(body.size, 60, 188, 134, 309)))
        colour = max(c for c in other.quantize(16).convert("RGBA").getcolors() if c[1][3] > 200 and sum(c[1][:3]) > 150)[1]
        full = Image.new("RGBA", body.size)
        full.paste(colour, mask=solid)
        d = ImageDraw.Draw(full)
        if key == "school":
            d.line([v * K for v in (86, 283, 112, 283)], fill=(91, 24, 30, 255), width=4 * K)
        else:                                                    # a cape is behind the whole body
            d.rectangle([v * K for v in (108, 200, 228, 300)], fill=colour)
        full.alpha_composite(out)
        far = other.crop((body.width // 2, 0, body.width, body.height)).getchannel("A")
        far = bright(far, 128).filter(ImageFilter.MinFilter(5)).getbbox()
        if key != "school" and far and far[3] - far[1] > 20 * K:                     # the far side: up to the shoulder, where the arm hides it
            y = far[1] + 4 * K
            row = other.getchannel("A").crop((body.width // 2, y, body.width, y + 1)).point(lambda v: 255 * (v > 128)).getbbox()
            x = body.width // 2 + row[2]
            d.polygon([(214 * K, 194 * K), (222 * K, 194 * K), (x - K, y), (214 * K, y)], fill=colour)
            edge = min((other.getpixel((x - n, y + K)) for n in range(2, 5 * K)), key=lambda c: sum(c[:3]) + (999 if c[3] < 200 else 0))
            d.line([(222 * K, 194 * K), (x - 3, y)], fill=edge, width=3 * K)
            full.alpha_composite(only(other, Wear.box(body.size, 210, 184, 336, 340)))
        return full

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
