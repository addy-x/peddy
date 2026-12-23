"""Make the app's pet pictures (peddy/pets) from the drawings in design/pet-concepts, which stay as they are.

  .venv/Scripts/python.exe packaging/make_pets.py
"""
import sys
from pathlib import Path

from PIL import Image, ImageChops, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from peddy import art  # noqa: E402

RIM = (236, 241, 246)
# drawing -> (name, points in closed-off background, {dark colour: lighter one}). The dark ones got lost on a dark taskbar;
# they also get a thin light rim, because their outline is as dark as the taskbar
PETS = {
    "run-1-bean": ("run-콩콩이", (), {}),
    "run-2-snail": ("run-링달팽이", ((420, 396),), {(28, 98, 122): (70, 168, 200)}),
    "run-3-boot": ("run-네모등딱지", (), {(28, 50, 100): (104, 134, 214)}),
    "fly-1-seed": ("fly-빙글씨앗", (), {}),
    "fly-2-ray": ("fly-꼬마가오리", (), {}),
    "fly-3-moth": ("fly-솜나방", (), {}),
}


def lighten(img: Image.Image, colours: dict) -> Image.Image:
    alpha = img.getchannel("A")
    rgb = img.convert("RGB")
    for old, new in colours.items():
        # how close each pixel is to the old colour, fading out so the edges stay soft
        far = ImageChops.difference(rgb, Image.new("RGB", rgb.size, old)).split()
        far = ImageChops.lighter(ImageChops.lighter(far[0], far[1]), far[2])
        near = far.point(lambda v: 255 if v <= 22 else max(0, round(255 * (1 - (v - 22) / 22))))
        rgb.paste(Image.new("RGB", rgb.size, new), mask=near)
    rgb.putalpha(alpha)
    return rgb


def rim(img: Image.Image, width: int) -> Image.Image:
    out = Image.new("RGBA", (img.width + 2 * width, img.height + 2 * width))
    out.paste(img, (width, width))
    wide = out.getchannel("A").filter(ImageFilter.MaxFilter(2 * width + 1))
    back = Image.new("RGBA", out.size, RIM)
    back.putalpha(wide)
    return Image.alpha_composite(back, out)


def main() -> None:
    art.BUILT_IN.mkdir(exist_ok=True)
    for source, (name, holes, colours) in PETS.items():
        img = art.cutout(Image.open(ROOT / "design" / "pet-concepts" / f"{source}.png"), holes)
        if colours:
            img = rim(lighten(img, colours), 11)
        img.thumbnail((art.WORK, art.WORK), Image.LANCZOS)
        img.save(art.BUILT_IN / f"{name}.png", optimize=True)
        print(name, img.size)


if __name__ == "__main__":
    main()
