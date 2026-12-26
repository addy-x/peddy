"""Make the pets' clothes, a set for some months, from the sheets that Gemini drew over those in design/pet-motion.

  .venv/Scripts/python.exe packaging/make_outfits.py FOLDER [set/sheet ...]

FOLDER is docs/winter-art of the branch winter-art: the sheets are large, so they are only there. Each drawing has to be where
it is in the sheet without clothes, give or take a few pixels, because it goes to the very same place: the pet neither
grows nor jumps when it changes. A sheet becomes a row in peddy/frames/outfits/<set>, and the mask of what is cloth in it,
so that a picked colour leaves that alone.

A new set needs a line in art.OUTFITS first. Hugo is dressed by make_hugo_outfits.py and
Lime by make_lime_outfits.py.
"""
import io
import subprocess
import sys
from collections import Counter
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageStat

from make_pets import BARE, LINES, OWN, PETS, ROOT, cells_of, cutout, drawn, in_a_row, places, shifted

from peddy import art, figure

STAR = Path(__file__).with_name("star.png")    # Gemini's mark, how much of its white is in each pixel
STAR_IN = 163                                  # how far the mark begins from the right and from the bottom, in every sheet
TWO_STARS = (("09-chuseok", "nimbus.png"),)     # these have a small mark as well, beside the drawing
OLDER = {("11-autumn", "inky-cheese.png"): (10, "7141d8c")}    # a drawing that was better in an older commit of the sheet
HUE = 12                    # of 256, how far a shade of the same colour can be
HIDES = "moth", "coco"      # sheets where Gemini left out a wing or a tail here and there that the cape does not cover


def sheet_of(folder: Path, key: str, source: str) -> Path | None:
    """Where the sheet of this pet in this set is: the sets were drawn at different times."""
    places = [folder / "motion" / key / f"{source}.png", *folder.glob(f"monthly/[0-9][0-9]-{key}/{source}.png"), folder / f"{source}-{key}-motion.png"]
    return next((p for p in places if p.is_file()), None)


def without_star(sheet: Image.Image) -> Image.Image:
    """The mark in the corner lies half see-through over the last drawing, so what is under it can be worked out. Where two
    sets were drawn side by side, the left one has none."""
    star = Image.open(STAR).convert("L")
    left, top = sheet.width - STAR_IN, sheet.height - STAR_IN
    box = (left, top, left + star.width, top + star.height)
    under = sheet.crop(box)
    r, g, b = under.split()
    inside = ImageChops.multiply(star.point(lambda v: 255 * (v > 126)), ImageChops.darker(ImageChops.darker(r, g), b).point(lambda v: 255 * (v < 110)))
    if ImageStat.Stat(inside).sum[0] > 255 * 40:      # half of white cannot be this dark
        return sheet
    seen, share = under.load(), star.load()
    for y in range(star.height):
        for x in range(star.width):
            a = share[x, y] / 255
            if a:
                seen[x, y] = tuple(min(255, max(0, round((v - 255 * a) / (1 - a)))) for v in seen[x, y])
    out = sheet.copy()
    out.paste(under, box)
    return out


def cut_clothes(sheet: Image.Image, own: int) -> Image.Image:
    """Like cutout, but only near the background: green or purple clothes keep their colour, which has some of it too."""
    out = cutout(sheet, own)
    r, g, b = sheet.split()
    if sheet.getpixel((3, 3))[1] > 128:
        much, least = ImageChops.subtract(g, ImageChops.lighter(r, b)), 130      # green sleeves have up to 110
    else:
        much, least = ImageChops.subtract(ImageChops.darker(r, b), g), 90        # purple capes have up to 70
    near = bright(much, least).filter(ImageFilter.MaxFilter(2 * (sheet.width // 256) + 1))
    out.paste(sheet.convert("RGBA"), mask=ImageChops.invert(near))
    return out


def nudged(img: Image.Image, plain: Image.Image) -> Image.Image:
    """Moved by the few pixels that Gemini drew it beside the one without clothes. A pixel in another colour counts only so
    much, so that the clothes do not pull."""
    box = plain.getbbox()
    box = box[0] - 8, box[1] - 8, box[2] + 8, box[3] + 8
    flat = lambda i: Image.alpha_composite(Image.new("RGBA", i.size, (255, 0, 255, 255)), i).convert("RGB")
    a, b = flat(plain.crop(box)), flat(img)

    def unlike(at: tuple[int, int]) -> int:
        far = ImageChops.difference(a, b.crop((box[0] - at[0], box[1] - at[1], box[2] - at[0], box[3] - at[1]))).convert("L")
        return sum(min(i, 40) * n for i, n in enumerate(far.histogram()))
    best = (0, 0)
    for step, reach in ((2, 4), (1, 1)):
        best = min(((best[0] + i * step, best[1] + j * step) for i in range(-reach, reach + 1) for j in range(-reach, reach + 1)), key=unlike)
    return shifted(img, *best)


def bright(img: Image.Image, limit: int) -> Image.Image:
    return img.point(lambda v: 255 * (v > limit))


def with_light(cells: list[Image.Image], colours: dict) -> list[Image.Image]:
    """The pet's dark colours made lighter, as in the one without clothes: whichever shade Gemini gave them, most of it
    gets the light colour itself."""
    for old, new in colours.items():
        hue, strong, high = Image.new("RGB", (1, 1), old).convert("HSV").getpixel((0, 0))
        parts, most = [], Counter()
        for img in cells:
            h, s, v = img.convert("RGB").convert("HSV").split()
            part = ImageChops.multiply(h.point(lambda x: 255 * (abs((x - hue + 128) % 256 - 128) <= 10)), img.getchannel("A"))
            for band, table in ((s, figure.slope(strong - 100, strong - 70)), (v, figure.slope(high * 0.65, high * 0.85)),
                                (v, figure.slope(high * 1.75, high * 1.5))):
                part = ImageChops.multiply(part, band.point(table))
            parts.append(part)
            most.update(dict(enumerate(v.histogram(bright(part, 200)))))
        k = 1 / max(1, sum(v * n for v, n in most.items()) / max(1, sum(most.values()))) * high
        lit = []
        for img, part in zip(cells, parts):
            rgb = img.convert("RGB")
            light = Image.merge("RGB", [c.point(lambda x, f=k * n / o: min(255, round(x * f))) for c, o, n in zip(rgb.split(), old, new)])
            rgb = Image.composite(light, rgb, part)
            rgb.putalpha(img.getchannel("A"))
            lit.append(rgb)
        cells = lit
    return cells


def with_disc(img: Image.Image, plain: Image.Image) -> Image.Image:
    """The spinning propeller as in the drawing without clothes, where the background showed through it. What is in front of
    it, like the sticks of Pepero Day, stays: that has a strong colour, and what is seen through the propeller has not."""
    r, g, b, a = plain.split()
    disc = ImageChops.multiply(bright(ImageChops.darker(ImageChops.darker(r, g), b), 170), bright(a, 200))
    left, top, right, bottom = plain.getbbox()
    ImageDraw.Draw(disc).rectangle((0, top + (bottom - top) // 3, *disc.size), fill=0)      # its feet are light too
    left, top, right, bottom = disc.getbbox()
    ring, near = Image.new("L", disc.size), Image.new("L", disc.size)
    ImageDraw.Draw(ring).ellipse((left - 4, top - 4, right + 3, bottom + 3), fill=255)
    ImageDraw.Draw(near).ellipse((left - 8, top - 8, right + 7, bottom + 3), fill=255)
    ImageDraw.Draw(near).rectangle((0, (top + bottom) // 2, *near.size), fill=0)
    h, s, _ = img.convert("RGB").convert("HSV").split()
    front = ImageChops.multiply(bright(s, 120), bright(img.getchannel("A"), 128))
    front = ImageChops.multiply(front, h.point(lambda v: 255 * (not 70 < v < 120 and not 175 < v < 225)))     # green or purple
    front = front.filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.MinFilter(7)).filter(ImageFilter.MaxFilter(5))
    ImageDraw.Draw(front).rectangle((0, bottom - 2, *front.size), fill=0)
    out = img.copy()
    out.paste((0, 0, 0, 0), mask=near)
    out.paste(plain, mask=ring)
    out.paste(img, mask=ImageChops.multiply(front, ImageChops.lighter(ring, near)))
    return out


def with_hidden(img: Image.Image, plain: Image.Image) -> Image.Image:
    """What was left out is put back behind the clothes."""
    gone = ImageChops.multiply(bright(plain.getchannel("A"), 200), bright(ImageChops.invert(img.getchannel("A")), 200))
    parts = gone.filter(ImageFilter.MinFilter(7)).filter(ImageFilter.MaxFilter(15))    # not the slivers along an edge
    behind = plain.copy()
    behind.putalpha(ImageChops.multiply(plain.getchannel("A"), parts))
    return Image.alpha_composite(behind, img)


def shades(imgs: list[Image.Image], masks: list[Image.Image]) -> dict:
    """How much of what is white in the masks has a colour, or one next to it, of 16 x 16 x 16."""
    counts: Counter = Counter()
    for img, mask in zip(imgs, masks):
        only = Image.new("RGBA", img.size)
        only.paste(img, mask=mask)
        for n, (r, g, b, a) in only.getcolors(img.width * img.height):
            if a > 200:
                counts[r >> 4, g >> 4, b >> 4] += n
    near = (-1, 0, 1)
    total = max(1, sum(counts.values()))
    out: Counter = Counter()
    for (r, g, b), n in counts.items():
        for i in near:
            for j in near:
                for k in near:
                    out[r + i, g + j, b + k] += n / total / (1 + abs(i) + abs(j) + abs(k))
    return out


def cloth(imgs: list[Image.Image], plains: list[Image.Image], shaded: bool) -> list[Image.Image]:
    """White where a drawing is not the pet itself. That can only be where it differs from the one without clothes, also from
    what is a pixel beside it. There the colour tells: is it one of the pet, or one of what reaches out over the pet? Where
    Gemini gave a pet other shades (`shaded`), the same hue in the same place is the pet too."""
    flat = lambda i: Image.alpha_composite(Image.new("RGBA", i.size, (0, 255, 0, 255)), i).convert("RGB")
    other, outside = [], []
    for img, plain in zip(imgs, plains):
        a, b, least = flat(img), flat(plain), None
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                far = ImageChops.difference(a, ImageChops.offset(b, dx, dy)).split()
                far = ImageChops.add(ImageChops.add(far[0], far[1]), far[2])
                least = ImageChops.darker(least, far) if least else far
        if shaded:
            (h, s, v), (h2, s2, v2) = a.convert("HSV").split(), b.convert("HSV").split()
            hue = ImageChops.difference(h, h2)
            same = ImageChops.darker(hue, ImageChops.invert(hue)).point(lambda d: 255 * (d <= HUE))
            for band in (s, s2, v, v2):
                same = ImageChops.multiply(same, bright(band, 70))
            least = ImageChops.subtract(least, same)
        other.append(ImageChops.multiply(bright(least, 45), bright(img.getchannel("A"), 0)))
        outside.append(ImageChops.subtract(other[-1], bright(plain.getchannel("A"), 0).filter(ImageFilter.MaxFilter(5))))
    pet, clothes = shades(plains, [bright(p.getchannel("A"), 200) for p in plains]), shades(imgs, outside)
    out = []
    for img, mask in zip(imgs, other):
        seen, at = img.load(), mask.load()
        left, top, right, bottom = mask.getbbox() or (0, 0, 0, 0)
        for y in range(top, bottom):
            for x in range(left, right):
                if at[x, y]:
                    r, g, b, _ = seen[x, y]
                    c = r >> 4, g >> 4, b >> 4
                    if pet[c] > 2 * clothes[c]:
                        at[x, y] = 0
        mask = mask.filter(ImageFilter.MedianFilter(5)).filter(ImageFilter.MaxFilter(7)).filter(ImageFilter.MinFilter(5))
        out.append(ImageChops.multiply(mask, bright(img.getchannel("A"), 0)))
    return out


def rows_of(path: Path, source: str) -> tuple[Image.Image, Image.Image]:
    """The row of drawings, and the row of masks of their clothes."""
    plain, bare, colours, lines = cells_of(source), BARE.get(source, ()), PETS[source][1], LINES.get(source, 3)
    if older := OLDER.get(path.parts[-2:]):
        old = subprocess.run(["git", "show", f"{older[1]}:./{path.name}"], cwd=path.parent, stdout=subprocess.PIPE, check=True).stdout
    sheet = without_star(Image.open(path).convert("RGB"))
    if path.parts[-2:] in TWO_STARS:
        sheet.paste(sheet.getpixel((3, 3)), (sheet.width - 90, sheet.height - 90, sheet.width, sheet.height))
    size = Image.open(ROOT / "design" / "pet-motion" / f"{source}.png").size

    def cells_in(sheet: Image.Image) -> list[Image.Image]:
        sheet = sheet.convert("RGBa").resize(size, Image.BOX if sheet.width % size[0] == 0 else Image.LANCZOS).convert("RGBA")
        return drawn(sheet, {}, lines)
    cells = cells_in(cut_clothes(sheet, OWN.get(source, 0)))
    if older:
        sheet = without_star(Image.open(io.BytesIO(old)).convert("RGB"))
        cells[older[0]] = cells_in(cut_clothes(sheet, OWN.get(source, 0)))[older[0]]
    assert len(cells) == len(plain) and all(c.getbbox() for c in cells)
    cells = [nudged(c, p) for c, p in zip(cells, plain)]
    if colours:
        cells = with_light(cells, colours)
    cells = [with_disc(c, p) if n in bare else with_hidden(c, p) if source in HIDES else c
             for n, (c, p) in enumerate(zip(cells, plain))]
    at, side = places(plain), figure.CELL
    masks = Image.new("L", (len(cells) * side, side))
    for n, (mask, (x, y)) in enumerate(zip(cloth(cells, plain, bool(colours)), at)):
        masks.paste(mask.crop((x, y, x + side, y + side)), (n * side, 0))
    return in_a_row(cells, at), masks


def main() -> None:
    folder, only = Path(sys.argv[1]), sys.argv[2:]
    for outfit in art.OUTFITS.values():
        for source, (name, _) in PETS.items():
            sheet = sheet_of(folder, outfit.key, source)
            if not sheet or only and f"{outfit.key}/{source}" not in only:
                continue
            row, masks = rows_of(sheet, source)
            out = art.CLOTHES / outfit.key / f"{Path(name).name}.png"
            out.parent.mkdir(parents=True, exist_ok=True)
            row.quantize(255, method=Image.Quantize.FASTOCTREE).save(out, optimize=True)
            masks.convert("1", dither=Image.Dither.NONE).save(out.with_name(f"{out.stem}-cloth.png"), optimize=True)
            print(outfit.key, name)


if __name__ == "__main__":
    main()
