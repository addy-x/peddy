"""Make the pets' clothes, a set for some months, from the sheets that Gemini drew over those in design/pet-motion.

  .venv/Scripts/python.exe packaging/make_outfits.py FOLDER [set/sheet ...]

FOLDER has a folder for each set, by its name in art.OUTFITS, and in it the sheets under their names in design/pet-motion:
santa/bean.png. They are large, so they are not on this branch but on winter-art, in docs/winter-art/motion. Each drawing has
to be where it is in the sheet without clothes, because it goes to the very same place: the pet neither grows nor jumps
when it changes. A sheet becomes a row in peddy/frames/outfits/<set>, and the mask of what is cloth in it, so that a
picked colour leaves that alone.

A new set needs a line in art.OUTFITS first. Hugo and Lime have no sheets, so they have no clothes yet.
"""
import sys
from collections import Counter
from pathlib import Path

from PIL import Image, ImageChops, ImageFilter

from make_pets import BARE, LINES, OWN, PETS, ROOT, cells_of, cutout, drawn, in_a_row, outlined, places

from peddy import art, figure

STAR = Path(__file__).with_name("star.png")    # Gemini's mark, how much of its white is in each pixel
STAR_AT, STAR_OF = (1885, 1885), 2048          # where it is, in a sheet of this size


HIDES = "moth", "coco"      # sheets where Gemini left out a wing or a tail here and there that the cape does not cover


def without_star(sheet: Image.Image) -> Image.Image:
    """The mark in the corner lies half see-through over the last drawing, so what is under it can be worked out."""
    if sheet.size != (STAR_OF, STAR_OF):
        return sheet
    star = Image.open(STAR).convert("L")
    box = (*STAR_AT, STAR_AT[0] + star.width, STAR_AT[1] + star.height)
    under = sheet.crop(box)
    seen, share = under.load(), star.load()
    for y in range(star.height):
        for x in range(star.width):
            a = share[x, y] / 255
            if a:
                seen[x, y] = tuple(min(255, max(0, round((v - 255 * a) / (1 - a)))) for v in seen[x, y])
    out = sheet.copy()
    out.paste(under, box)
    return out


def bright(img: Image.Image, limit: int) -> Image.Image:
    return img.point(lambda v: 255 * (v > limit))


def with_blades(img: Image.Image, plain: Image.Image) -> Image.Image:
    """The spinning propeller as in the drawing without clothes, where the background showed through it."""
    lost = ImageChops.multiply(bright(ImageChops.invert(img.getchannel("A")), 55), bright(plain.getchannel("A"), 200))
    out = img.copy()
    out.paste(plain, mask=lost.filter(ImageFilter.MinFilter(3)).filter(ImageFilter.MaxFilter(3)))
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


def cloth(imgs: list[Image.Image], plains: list[Image.Image]) -> list[Image.Image]:
    """White where a drawing is not the pet itself. That can only be where it differs from the one without clothes, also from
    what is a pixel beside it. There the colour tells: is it one of the pet, or one of what reaches out over the pet?"""
    flat = lambda i: Image.alpha_composite(Image.new("RGBA", i.size, (0, 255, 0, 255)), i).convert("RGB")
    other, outside = [], []
    for img, plain in zip(imgs, plains):
        a, b, least = flat(img), flat(plain), None
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                far = ImageChops.difference(a, ImageChops.offset(b, dx, dy)).split()
                far = ImageChops.add(ImageChops.add(far[0], far[1]), far[2])
                least = ImageChops.darker(least, far) if least else far
        other.append(ImageChops.multiply(bright(least, 45), bright(img.getchannel("A"), 0)))
        outside.append(ImageChops.subtract(other[-1], bright(plain.getchannel("A"), 0).filter(ImageFilter.MaxFilter(5))))
    pet, clothes = shades(plains, [bright(p.getchannel("A"), 200) for p in plains]), shades(imgs, outside)
    out = []
    for img, mask in zip(imgs, other):
        seen, at = img.load(), mask.load()
        left, top, right, bottom = mask.getbbox()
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


def rows_of(folder: Path, outfit: str, source: str) -> tuple[Image.Image, Image.Image]:
    """The row of drawings, and the row of masks of their clothes."""
    plain, bare = cells_of(source), BARE.get(source, ())
    sheet = cutout(without_star(Image.open(folder / outfit / f"{source}.png").convert("RGB")), OWN.get(source, 0))
    size = Image.open(ROOT / "design" / "pet-motion" / f"{source}.png").size
    sheet = sheet.convert("RGBa").resize(size, Image.BOX).convert("RGBA")
    cells = drawn(sheet, PETS[source][1], LINES.get(source, 3))
    assert len(cells) == len(plain) and all(c.getbbox() for c in cells)
    cells = [outlined(with_blades(c, p), 3) if n in bare else with_hidden(c, p) if source in HIDES else c
             for n, (c, p) in enumerate(zip(cells, plain))]
    at, side = places(plain), figure.CELL
    masks = Image.new("L", (len(cells) * side, side))
    for n, (mask, (x, y)) in enumerate(zip(cloth(cells, plain), at)):
        masks.paste(mask.crop((x, y, x + side, y + side)), (n * side, 0))
    return in_a_row(cells, at), masks


def main() -> None:
    folder, only = Path(sys.argv[1]), sys.argv[2:]
    for outfit in art.OUTFITS.values():
        for source, (name, _) in PETS.items():
            sheet = folder / outfit.key / f"{source}.png"
            if not sheet.is_file() or only and f"{outfit.key}/{source}" not in only:
                continue
            row, masks = rows_of(folder, outfit.key, source)
            out = art.CLOTHES / outfit.key / f"{Path(name).name}.png"
            out.parent.mkdir(parents=True, exist_ok=True)
            row.quantize(255, method=Image.Quantize.FASTOCTREE).save(out, optimize=True)
            masks.convert("1", dither=Image.Dither.NONE).save(out.with_name(f"{out.stem}-cloth.png"), optimize=True)
            print(outfit.key, name)


if __name__ == "__main__":
    main()
