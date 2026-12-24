from PIL import Image, ImageDraw

from peddy import art


# ---- pictures

def test_the_built_in_pets():
    pets = art.catalog((art.BUILT_IN,))
    assert {n: p.flies for n, p in pets.items()} == {
        "Bonk": False, "Donut": False, "Tank": False, "Twirl": True, "Manto": True, "Mochi": True,
        "Lotl": False, "Maple": False, "Nimbus": False, "Pip": False, "Echo": True,
        "Yuzu": False, "Inky": False, "Coco": False, "Hugo": False, "Lime": False, "Bloop": True, "Zip": True}
    assert [n for n, p in pets.items() if p.crawls] == ["Lime"]
    assert next(iter(pets)) == art.DEFAULT == "Manto"     # the menu shows them in this order
    assert [n for n in pets][1:3] == ["Bonk", "Coco"]
    for p in pets.values():
        img = art.load(p)
        corner = [img.getpixel(at)[3] for at in ((0, 0), (img.width - 1, 0))]
        assert img.mode == "RGBA" and min(corner) == 0, p.name


def test_a_picture_in_the_folder_is_a_new_pet(tmp_path):
    for name in ("run-말.png", "fly-드래곤.PNG", "crawl-젤리.png", "불사조.jpg", "notes.txt"):
        (tmp_path / name).write_bytes(b"x")
    pets = art.catalog((tmp_path, tmp_path / "missing"))
    assert {n: p.flies for n, p in pets.items()} == {"말": False, "불사조": False, "젤리": False, "드래곤": True}
    assert [n for n, p in pets.items() if p.crawls] == ["젤리"]


def test_your_own_picture_replaces_one_with_the_same_name(tmp_path):
    (tmp_path / "fly-Bonk.png").write_bytes(b"x")
    assert art.catalog((art.BUILT_IN, tmp_path))["Bonk"].path.parent == tmp_path


def test_background_goes_but_white_inside_stays():
    img = Image.new("RGB", (100, 100), "white")
    d = ImageDraw.Draw(img)
    d.ellipse((10, 20, 89, 79), fill="red", outline="black", width=5)
    d.ellipse((25, 40, 39, 54), fill="white", outline="black", width=3)   # an eye
    d.ellipse((60, 40, 74, 54), fill="white", outline="black", width=3)   # a hole
    out = art.cutout(img, holes=((67, 47),))
    assert abs(out.width - 80) <= 2 and abs(out.height - 60) <= 2
    left, top = 10, 20
    assert out.getpixel((0, 0))[3] == 0
    assert out.getpixel((32 - left, 47 - top)) == (255, 255, 255, 255)
    assert out.getpixel((67 - left, 47 - top))[3] == 0


def test_a_see_through_picture_keeps_its_white():
    img = Image.new("RGBA", (50, 50))
    ImageDraw.Draw(img).rectangle((10, 10, 39, 39), fill="white")
    out = art.cutout(img)
    assert out.size == (30, 30) and out.getpixel((0, 0)) == (255, 255, 255, 255)
