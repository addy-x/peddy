"""The pet pictures: which ones there are, and getting them ready to draw.

A pet is one picture, and its file name says the rest: "run-말.png" runs on the taskbar, "crawl-젤리.png" crawls
along it, "fly-드래곤.png" flies over it; without any of these it runs. The character looks to the right. A picture with a see-through
background is used as it is; from any other one the plain background is removed.

peddy/pets/     the pets that come with the app, made by packaging/make_pets.py (Hugo by make_hugo.py; Lime came finished)
~/.peddy/pets/  your own; one with the same name replaces the app's
"""
from __future__ import annotations

import random
from dataclasses import dataclass, replace
from datetime import date
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw

from . import store

BUILT_IN = Path(__file__).parent / "pets"
OWN = store.PETS
TYPES = (".png", ".webp", ".jpg", ".jpeg")
DEFAULT = "Manto"
# their names until 0.2, which may still be in the settings
OLD_NAMES = {"콩콩이": "Bonk", "링달팽이": "Donut", "네모등딱지": "Tank",
             "빙글씨앗": "Twirl", "꼬마가오리": "Manto", "솜나방": "Mochi"}
WORK = 256           # pictures are prepared at this size, then shrunk to the taskbar
BACKGROUND = 200     # how far (r + g + b) from the corner's colour still counts as background


@dataclass(frozen=True)
class Pet:
    name: str
    flies: bool
    path: Path
    crawls: bool = False
    changed: int = 0    # so that a picture replaced under the same name is read again
    wears: str = ""     # the key of its outfit


# coats of built-in pets, picked like a colour: name in the menu -> end of the file name in the folders coats
COATS = {"Inky": {"치즈": "cheese", "고등어": "mackerel"}}


def coats(pet: Pet | None) -> tuple[str, ...]:
    return tuple(COATS.get(pet.name, ())) if pet and pet.path.parent == BUILT_IN else ()


def coated(pet: Pet, colour: str) -> Pet:
    """The same pet in the picked coat, if it has one of that name."""
    if colour not in coats(pet):
        return pet
    return replace(pet, path=BUILT_IN / "coats" / f"{pet.path.stem}-{COATS[pet.name][colour]}.png")


@dataclass(frozen=True)
class Outfit:
    key: str        # its folder in CLOTHES
    month: int      # when it is worn without being picked
    days: tuple[int, int] | None = None     # only from this day to that one, and then before one for the whole month


# name in the menu -> outfit, made by packaging/make_outfits.py. Of several in one month another one is worn each day
OUTFITS = {
    "새해": Outfit("newyear", 1), "설날 한복": Outfit("hanbok", 2), "병아리 책가방": Outfit("school", 3), "벚꽃": Outfit("blossom", 4),
    "카네이션": Outfit("carnation", 5), "우비": Outfit("rain", 6), "물놀이": Outfit("beach", 7), "수박 모자": Outfit("summer", 8),
    "추석 한복": Outfit("chuseok", 9), "핼러윈": Outfit("halloween", 10), "단풍 목도리": Outfit("autumn", 11),
    "빼빼로데이": Outfit("pepero", 11, (5, 11)),
    "산타": Outfit("santa", 12), "루돌프": Outfit("rudolph", 12)}
CLOTHES = Path(__file__).parent / "frames" / "outfits"


def dressed(pet: Pet, name: str | None) -> Pet:
    """The same pet, in its coat, in this outfit, if there are drawings of it."""
    if name not in OUTFITS or pet.path.parent not in (BUILT_IN, BUILT_IN / "coats"):
        return pet
    key = OUTFITS[name].key
    return replace(pet, wears=key) if (CLOTHES / key / f"{pet.path.stem}.png").is_file() else pet


def of_the_day(pet: Pet, day: date) -> str | None:
    """The outfit for this day, or else for this month. The date alone draws one of several, so it is the same all day, also after a restart."""
    ours = [n for n, o in OUTFITS.items() if o.month == day.month and dressed(pet, n) is not pet]
    names = [n for n in ours if (d := OUTFITS[n].days) and d[0] <= day.day <= d[1]] or [n for n in ours if not OUTFITS[n].days]
    return random.Random(day.isoformat()).choice(names) if names else None


def read_name(stem: str) -> tuple[str, str]:
    """'fly-드래곤' -> ('드래곤', 'fly')."""
    kind, dash, name = stem.partition("-")
    if dash and name.strip() and kind.strip().lower() in ("run", "crawl", "fly"):
        return name.strip(), kind.strip().lower()
    return stem.strip(), "run"


def catalog(folders: tuple[Path, ...] | None = None) -> dict[str, Pet]:
    """{name: Pet}, the app's own first: the default one, then runners before flyers."""
    found: dict[str, Pet] = {}
    for folder in folders or (BUILT_IN, OWN):
        pets = []
        try:
            for f in folder.iterdir():
                if f.suffix.lower() in TYPES and f.is_file():
                    name, kind = read_name(f.stem)
                    pets.append(Pet(name, kind == "fly", f, kind == "crawl", f.stat().st_mtime_ns))
        except OSError:
            pass  # no such folder, or a file that went away meanwhile
        for pet in sorted(pets, key=lambda p: (p.name != DEFAULT, p.flies, p.name)):
            found[pet.name] = pet
    return found


def cutout(img: Image.Image, holes: tuple[tuple[int, int], ...] = ()) -> Image.Image:
    """The character alone, cropped. Only background joined to the edge goes, so white eyes stay; `holes` are
    points in closed-off background, such as the middle of a ring."""
    img = img.convert("RGBA")
    if img.getchannel("A").getextrema()[0] > 250:  # nothing is see-through yet
        rgb = Image.new("RGB", (img.width + 2, img.height + 2), img.getpixel((0, 0))[:3])
        rgb.paste(img.convert("RGB"), (1, 1))  # a frame of background joins all the outside parts
        mask = rgb.copy()
        for at in ((0, 0), *((x + 1, y + 1) for x, y in holes)):
            ImageDraw.floodfill(mask, at, (255, 0, 254), thresh=BACKGROUND)
        r, g, b = mask.split()
        gone = Image.merge("RGB", (r.point(lambda v: 255 * (v == 255)), g.point(lambda v: 255 * (v == 0)),
                                   b.point(lambda v: 255 * (v == 254)))).split()
        gone = ImageChops.multiply(ImageChops.multiply(*gone[:2]), gone[2])
        rgb.putalpha(ImageChops.invert(gone))
        img = rgb
    box = img.getchannel("A").getbbox()
    if not box:
        raise ValueError("the picture is empty")
    return img.crop(box)


def load(pet: Pet) -> Image.Image:
    img = Image.open(pet.path)
    img.load()
    if max(img.size) > 2 * WORK:  # removing the background of a big picture takes seconds
        img = img.convert("RGBA")
        img.thumbnail((2 * WORK, 2 * WORK), Image.LANCZOS)
    return cutout(img)


def fit(img: Image.Image, width: int, height: int) -> Image.Image:
    k = min(width / img.width, height / img.height)
    return img.resize((max(1, round(img.width * k)), max(1, round(img.height * k))), Image.LANCZOS)


def icon(pet: Pet, size: int) -> Image.Image:
    """The pet in the middle of a see-through square."""
    return framed(load(pet), size)


def framed(img: Image.Image, size: int) -> Image.Image:
    img = fit(img, size, size)
    out = Image.new("RGBA", (size, size))
    out.paste(img, ((size - img.width) // 2, (size - img.height) // 2))
    return out
