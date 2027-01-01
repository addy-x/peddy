"""Makes the emoticons for the menu in Teams (peddy/emoticons) out of larger ones.

  python packaging/make_emoticons.py <folder>

The folder has one for each pet with its pictures, e.g. Manto/01_넵.png, and the same ones without words in Manto/notext.
What goes into Teams is 200 pixels at most (SIZES in peddy/teams/book.py), and a cell of the menu takes 95 at 100 % and 238 at
250 %. So 240 are enough. The file names stay, since favourites and the order are kept by them.
"""
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from PIL import Image

OUT = Path(__file__).resolve().parent.parent / "peddy" / "emoticons"
SIZE, QUALITY = 240, 85


def make(source: Path, to: Path) -> int:
    with Image.open(source) as img:
        img = img.convert("RGBA")
    k = SIZE / max(img.size)
    if k < 1:
        img = img.resize((round(img.width * k), round(img.height * k)), Image.LANCZOS)
    to.parent.mkdir(parents=True, exist_ok=True)
    img.save(to, "WEBP", quality=QUALITY, alpha_quality=90, method=6, use_sharp_yuv=True)
    return to.stat().st_size


def main() -> None:
    folder = Path(sys.argv[1])
    found = [f for f in sorted(folder.rglob("*")) if f.suffix.lower() in (".png", ".webp")]
    with ProcessPoolExecutor() as pool:
        sizes = list(pool.map(make, found, [OUT / f.relative_to(folder).with_suffix(".webp") for f in found], chunksize=16))
    print(f"{len(sizes)} pictures, {sum(sizes) / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
