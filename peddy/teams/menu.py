"""이모티콘 메뉴의 그림과 누르기. 창을 모른다. 자리는 모두 배율 100%의 점이고, 메뉴의 왼쪽 위가 (0, 0)이다."""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from typing import Callable

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

from .book import FAVORITES, RECENT, SIZES, Book
from .icons import icon

W, H, EDGE = 376, 413, 12       # 메뉴의 크기와, 그 바깥 그림자가 차지하는 폭
SIDE, HEAD = 54, 48
CELL, STEP, LEFT, TOP = 101, 103, SIDE + 6, 6     # 이모티콘 칸
FACE, ROW, FACES = 34, 45, 101      # 캐릭터 그림, 한 줄의 높이, 목록이 시작하는 곳
PIN = (341, 10, 369, 38)
SIZE = (216, 10, 336, 38)
TEXT = (172, 10, 210, 38)
STAR = 24
NEAR = 5        # 이만큼 움직이면 누르기가 아니라 끌기
FAR = 24        # 메뉴에서 이만큼 벗어난 곳에 놓으면 옮기지 않는다
KEPT = 240      # 줄여 둔 그림을 이만큼까지 들고 있는다


@dataclass(frozen=True)
class Look:
    panel: str
    side: str
    line: str
    picked: str
    accent: str
    icon: str
    text: str
    quiet: str
    box: str        # 크기 고르기의 바탕
    chosen: str
    over: str       # 마우스를 올린 칸
    bar: str
    faint: float    # 그림이 없는 캐릭터의 진하기


LIGHT = Look("#ffffff", "#f4f5f9", "#e1e3ea", "#dde1f8", "#4a4db0", "#686c7e", "#202124", "#686c7e", "#eceef4", "#ffffff", "#eceffa", "#c3c6d2", .40)
DARK = Look("#2b2c33", "#23242a", "#3d3f49", "#434775", "#a5a9f7", "#b4b7c4", "#ffffff", "#a9acb9", "#212228", "#484b58", "#3a3c47", "#5d606e", .42)
GOLD, BROWN = "#ffc22e", "#b87a00"


@lru_cache(maxsize=None)
def font(name: str, px: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(name, px)


def inside(x: float, y: float, box: tuple) -> bool:
    return box[0] <= x < box[2] and box[1] <= y < box[3]


@lru_cache(maxsize=256)
def rounded(w: int, h: int, radius: float, fill: str | None, line: str | None, width: int) -> Image.Image:
    big = Image.new("RGBA", (w * 4, h * 4))
    ImageDraw.Draw(big).rounded_rectangle((0, 0, w * 4 - 1, h * 4 - 1), radius * 4, fill, line, width * 4 if line else 0)
    return big.resize((w, h), Image.LANCZOS)


def faded(img: Image.Image, k: float) -> Image.Image:
    img = img.copy()
    img.putalpha(img.getchannel("A").point(lambda v: round(v * k)))
    return img


class Pen:
    """배율을 곱해 그린다."""

    def __init__(self, img: Image.Image, scale: float) -> None:
        self.img, self.s, self.d = img, scale, ImageDraw.Draw(img)

    def px(self, v: float) -> int:
        return round(v * self.s)

    def box(self, b: tuple, radius: float = 0, fill: str | None = None, line: str | None = None, width: float = 1) -> None:
        x, y = self.px(b[0]), self.px(b[1])
        self._lay(rounded(self.px(b[2]) - x, self.px(b[3]) - y, radius * self.s, fill, line, max(1, self.px(width))), x, y)

    def _lay(self, img: Image.Image, x: int, y: int) -> None:
        """왼쪽이나 위로 나간 만큼은 잘라서. 다 나갔으면 그리지 않는다(Pillow는 이때 오류를 낸다)."""
        if x < self.img.width and y < self.img.height and x + img.width > 0 and y + img.height > 0:
            self.img.alpha_composite(img, (max(0, x), max(0, y)), (max(0, -x), max(0, -y)))

    def put(self, img: Image.Image, x: float, y: float) -> None:
        """가운데가 (x, y)에 오게."""
        self._lay(img, self.px(x) - img.width // 2, self.px(y) - img.height // 2)

    def text(self, x: float, y: float, s: str, size: float, fill: str, bold: bool = False, anchor: str = "mm") -> float:
        f = font("malgunbd.ttf" if bold else "malgun.ttf", self.px(size))
        self.d.text((self.px(x), self.px(y)), s, fill, f, anchor)
        return f.getlength(s) / self.s

    def icon(self, x: float, y: float, name: str, size: float, fill: str, edge: str | None = None) -> None:
        self.put(icon(name, self.px(size), fill, edge), x, y)


class Menu:
    def __init__(self, book: Book, face: Callable[[str], Image.Image], pick: Callable[[str], None]) -> None:
        self.book, self.face, self.pick = book, face, pick
        self.pinned = False
        self.view = book.start()
        self.items: list[str] = []
        self.down = self.slid = 0.0     # 굴린 만큼: 이모티콘, 캐릭터
        self.to_down = self.to_slid = 0.0       # 굴러가는 중이면 멈출 곳
        self.at: tuple[float, float] | None = None
        self.held: tuple | None = None      # (누른 것, x, y)
        self.drag: str | None = None
        self.ask: tuple[float, float, str] | None = None    # 우클릭 메뉴의 자리와 대상
        self.say = ""
        self.version = 0        # 다시 그려야 할 때마다 커진다
        self.small: dict[tuple, Image.Image] = {}
        self.main = ""
        self.open()

    def open(self) -> None:
        self.book.scan()
        self.main = self.book.main()
        self.at = self.held = self.drag = self.ask = None
        self.say, self.slid, self.to_slid = "", 0.0, 0.0
        self.go(self.book.start())

    def go(self, view: str) -> None:
        self.view, self.items, self.down, self.to_down = view, self.book.listed(view), 0.0, 0.0
        side = self.book.side()
        if view in side:        # 고른 캐릭터가 보이게
            y = side.index(view) * ROW
            self.slid = self.to_slid = self._side(min(max(self.slid, y + ROW + 20 - (H - FACES)), max(0, y - 20)))
        self.version += 1

    def check(self) -> None:
        """Peddy에서 캐릭터를 바꿨으면 목록도 바꾼다."""
        if self.book.main() != self.main and not self.drag:
            self.main = self.book.main()
            self.version += 1

    def cancel(self) -> None:
        """누르거나 끌던 것을 없던 일로. 메뉴가 닫히거나 창이 바뀌었을 때."""
        if self.held or self.drag:
            self.held = self.drag = None
            self.version += 1

    def busy(self) -> bool:
        return self.pinned or self.drag is not None

    # ---- 자리 ----

    def _side(self, v: float) -> float:
        return max(0.0, min(v, len(self.book.names) * ROW + 4 - (H - FACES)))

    def _down(self, v: float) -> float:
        rows = -(-len(self.items) // 3)
        return max(0.0, min(v, rows * STEP + 2 * TOP - (H - HEAD)))

    def cell(self, i: int) -> tuple[float, float, float, float]:
        x, y = LEFT + i % 3 * STEP, HEAD + TOP + i // 3 * STEP - self.down
        return x, y, x + CELL, y + CELL

    def cta(self) -> tuple | None:
        return (149, 297, 281, 331) if not self.items and self.view in (FAVORITES, RECENT) else None

    def sized(self) -> bool:
        """크기 고르기가 나오는 화면인지."""
        return bool(self.items) or self.view in (FAVORITES, RECENT)

    def asked(self) -> tuple | None:
        if not self.ask:
            return None
        x, y = min(self.ask[0], W - 168), min(self.ask[1], H - 44)
        return x, y, x + 160, y + 36

    def hit(self, x: float, y: float) -> tuple | None:
        """그 점에 있는 것: (종류, 무엇)."""
        if not (0 <= x < W and 0 <= y < H):
            return None
        if self.ask:
            return ("home", self.ask[2]) if inside(x, y, self.asked()) else ("away", None)
        if x < SIDE:
            if y < 49:
                return "side", FAVORITES
            if y < 94:
                return "side", RECENT
            i = int((y - FACES + self.slid) // ROW)
            names = self.book.side()
            if y >= FACES and i < len(names):
                if y < FACES + 16 and self.slid > 0:
                    return "slide", -1
                if y >= H - 18 and self.slid < self._side(1e9):
                    return "slide", 1
                return "side", names[i]
            return None
        if y < HEAD:
            if inside(x, y, PIN):
                return "pin", None
            if self.sized() and inside(x, y, TEXT):
                return "text", None
            if self.sized() and inside(x, y, SIZE):
                return "size", list(SIZES.values())[int((x - SIZE[0]) // 40)]
            return None
        for i in range(len(self.items)):
            b = self.cell(i)
            if inside(x, y, b):
                top = y < b[1] + STAR + 2
                if top and x < b[0] + STAR + 2:
                    return "star", self.items[i]
                return "pin one" if top and x < b[0] + 2 * STAR + 2 and self.view != RECENT else "one", self.items[i]
        b = self.cta()
        return ("side", self.book.with_pictures()) if b and inside(x, y, b) else None

    def _over(self) -> tuple | None:
        """마우스 아래에서 겉모습이 바뀌는 것."""
        return self.hit(*self.at) if self.at else None

    # ---- 마우스 ----

    def move(self, x: float, y: float) -> None:
        before, self.at = (self._over(), self.at), (x, y)
        if self.held and self.held[0] and not self.drag:
            (kind, what), x0, y0 = self.held
            if kind == "side" and what in self.book.names and y0 >= FACES and x0 < SIDE and abs(y - y0) > NEAR:
                self.drag = what
            elif kind == "one" and self.view != RECENT and max(abs(x - x0), abs(y - y0)) > NEAR:
                self.drag = what
        if self.drag:
            self.say = ""
            self.version += before[1] != self.at
        elif self._over() != before[0]:
            self.version += 1

    def leave(self) -> None:
        if self.at and not self.drag:
            self.at = None
            self.version += 1

    def press(self, x: float, y: float) -> None:
        self.held = self.hit(x, y), x, y

    def near(self) -> bool:
        """끌고 있는 것을 놓으면 옮겨지는 곳에 있는지."""
        return bool(self.at) and inside(*self.at, (-FAR, -FAR, W + FAR, H + FAR))

    def target(self) -> int:
        """끌고 있는 것이 들어갈 자리. 마우스 아래의 칸이고, 이모티콘은 고정한 것끼리와 나머지끼리를 넘지 않는다."""
        x, y = self.at
        if "/" not in self.drag:
            return max(0, min(int((y - FACES + self.slid) // ROW), len(self.book.names) - 1))
        first = len(self.book.pins(self.view))
        low, high = (0, first - 1) if self.drag in self.items[:first] else (first, len(self.items) - 1)
        col = max(0, min(int((x - LEFT) // STEP), 2))
        return max(low, min(int((y - HEAD - TOP + self.down) // STEP) * 3 + col, high))

    def moved(self, now: list[str]) -> list[str]:
        """끌고 있는 것을 지금 놓으면 될 순서."""
        if not self.drag or self.drag not in now or not self.near():
            return now
        rest = [n for n in now if n != self.drag]
        rest.insert(self.target(), self.drag)
        return rest

    def release(self, x: float, y: float) -> None:
        held, self.held = self.held, None
        if self.drag:
            self.at = x, y
            if self.near() and "/" in self.drag:
                self.book.place(self.view, self.drag, self.target())
                self.items = self.book.listed(self.view)
            elif self.near():
                self.book.move(self.drag, self.target())
            self.drag = None
            self.version += 1
            return
        what = self.hit(x, y)
        if not held or held[0] != what or what is None:
            return
        kind, v = what
        if kind == "side":
            self.go(v)
        elif kind == "slide":
            self.to_slid = self._side(self.to_slid + v * 3 * ROW)
        elif kind == "size":
            self.book.resize(v)
        elif kind == "text":
            self.book.write()
        elif kind == "pin":
            self.pinned = not self.pinned
        elif kind in ("star", "pin one"):
            if kind == "star":
                self.book.star(v)
            else:
                self.book.pin(self.view, v)
            if kind == "pin one" or self.view == FAVORITES:
                self.items = self.book.listed(self.view)
                self.down = self.to_down = self._down(self.down)
        elif kind == "one":
            self.pick(v)
        elif kind in ("home", "away"):
            if kind == "home":
                self.book.go_home(v)
            self.ask = None
        self.version += 1

    def right(self, x: float, y: float) -> None:
        if self.held or self.drag:
            return
        self.ask = None
        what = self.hit(x, y)
        if what and what[0] == "side" and x < SIDE:
            self.ask = x + 6, y + 4, what[1]
        self.version += 1

    def wheel(self, x: float, notches: float) -> None:
        """위로 굴리면 양수."""
        if self.ask:
            return
        if x < SIDE:
            self.to_slid = self._side(self.to_slid - notches * ROW * 1.5)
        else:
            self.to_down = self._down(self.to_down - notches * STEP * .7)

    def creep(self) -> None:
        """한 번 불릴 때마다 조금씩 굴러간다. 끌어서 끝에 대고 있으면 저절로 굴러간다."""
        if self.drag and self.near():
            y = self.at[1]
            if "/" in self.drag:
                by = -7 if y < HEAD + 26 else 7 if y > H - 26 else 0
                self.to_down = self._down(self.to_down + by)
            else:
                by = -5 if y < FACES + 24 else 5 if y > H - 24 else 0
                self.to_slid = self._side(self.to_slid + by)
        before = self.down, self.slid
        for name, to in (("down", self.to_down), ("slid", self.to_slid)):
            gap = to - getattr(self, name)
            if gap:
                setattr(self, name, to if abs(gap) < 1 else getattr(self, name) + gap * .35)
        self.version += before != (self.down, self.slid)

    def warm(self, scale: float) -> None:
        """아직 안 보이는 이모티콘을 한 번에 하나씩 미리 줄여 둔다. 굴릴 때 멈칫하지 않게."""
        size = round((CELL - 6) * scale)
        one = next((one for one in self.items if (one, size, 1.0, self.book.bare(one)) not in self.small), None)
        if one and len(self.items) < KEPT - 60:
            self._small(one, size)

    def tell(self, text: str) -> None:
        self.say = text
        self.version += 1

    # ---- 그림 ----

    def _small(self, what: str, size: int, k: float = 1.0) -> Image.Image:
        """캐릭터나 이모티콘을 size 점 안에 맞춘 그림."""
        key = what, size, k, self.book.bare(what)
        if key not in self.small:
            if "/" in what:
                img = self._read(what)
            else:
                img = self.face(what).convert("RGBA")
            r = size / max(img.size)
            img = img.resize((max(1, round(img.width * r)), max(1, round(img.height * r))), Image.LANCZOS)
            while len(self.small) >= KEPT:
                self.small.pop(next(iter(self.small)))
            self.small[key] = faded(img, k) if k < 1 else img
        else:
            self.small[key] = self.small.pop(key)       # 오래 안 쓴 것부터 버리게 뒤로
        return self.small[key]

    def _read(self, one: str) -> Image.Image:
        """깨졌거나 없어진 그림 하나 때문에 메뉴가 서지 않게, 그때는 빈 칸."""
        try:
            with Image.open(self.book.path(one)) as f:
                return f.convert("RGBA")
        except (OSError, ValueError, SyntaxError):
            return Image.new("RGBA", (8, 8))

    def draw(self, scale: float, dark: bool) -> Image.Image:
        """그림자까지. 메뉴는 (EDGE, EDGE)에서 시작한다."""
        look = DARK if dark else LIGHT
        img = Image.new("RGBA", (round(W * scale), round(H * scale)), look.panel)
        pen = Pen(img, scale)
        self._side_drawn(pen, look)
        self._cells(pen, look)
        self._head(pen, look)
        for b in ((SIDE, 0, SIDE + 1, H), (SIDE, HEAD - 1, W, HEAD)):
            pen.d.rectangle((pen.px(b[0]), pen.px(b[1]), pen.px(b[2]) - 1, pen.px(b[3]) - 1), look.line)
        if self.drag and self.at:
            x, y = self.at
            if "/" in self.drag:
                pen.put(faded(self._small(self.drag, pen.px(CELL - 6)), .9), x, y)
            else:
                pen.box((16, y - 21, 60, y + 21), 9, look.picked, look.accent)
                pen.put(self._small(self.drag, pen.px(FACE)), 38, y)
        if self.ask:
            x, y, r, b = self.asked()
            over = self._over() == ("home", self.ask[2])
            pen.box((x, y, r, b), 8, look.over if over else look.panel, look.line)
            pen.icon(x + 18, y + 18, "home", 16, look.accent)
            pen.text(x + 32, y + 18, "시작 화면 고정 풀기" if self.book.home == self.ask[2] else "시작 화면으로 고정", 12, look.text, anchor="lm")
        if self.say:
            wide = font("malgun.ttf", pen.px(12)).getlength(self.say) / scale + 28
            mid = (SIDE + W) / 2
            pen.box((mid - wide / 2, H - 46, mid + wide / 2, H - 16), 15, look.text)
            pen.text(mid, H - 31, self.say, 12, look.panel)
        return self._framed(img, scale, look)

    def _framed(self, img: Image.Image, scale: float, look: Look) -> Image.Image:
        w, h, e, line = *img.size, round(EDGE * scale), max(1, round(scale))
        img.putalpha(ImageChops.multiply(img.getchannel("A"), rounded(w, h, 11 * scale, "#ffffff", None, 0).getchannel("A")))
        img.alpha_composite(rounded(w, h, 11 * scale, None, look.line, line))
        out = shadow(w, h, e, scale, look is DARK).copy()
        out.alpha_composite(img, (e, e))
        return out

    def _item(self, pen: Pen, look: Look, y: float, key: str) -> None:
        """왼쪽 한 줄의 바탕과 집 모양."""
        if self.view == key:
            pen.box((5, y - 21, 49, y + 21), 9, look.picked)
            pen.box((1, y - 11, 3.5, y + 11), 1, look.accent)
        elif self._over() == ("side", key) and not self.drag and self.at[0] < SIDE:
            pen.box((5, y - 21, 49, y + 21), 9, look.over)

    def _home(self, pen: Pen, look: Look, y: float, key: str) -> None:
        if self.book.home == key:
            pen.box((34, y + 5, 50, y + 21), 8, look.side, look.line)
            pen.icon(42, y + 13, "home", 11, look.accent)

    def _side_drawn(self, pen: Pen, look: Look) -> None:
        pen.d.rectangle((0, 0, pen.px(SIDE) - 1, pen.img.height), look.side)
        top = pen.px(FACES)
        part = Image.new("RGBA", (pen.px(SIDE), pen.img.height - top), look.side)
        faces = Pen(part, pen.s)
        for i, name in enumerate(self.moved(self.book.side())):
            y = i * ROW + 23 - self.slid
            if -ROW < y < H - FACES + ROW:
                if name == self.drag:       # 놓으면 들어갈 빈자리
                    faces.box((7, y - 19, 47, y + 19), 8, None, look.accent)
                    continue
                self._item(faces, look, y, name)
                k = 1 if name in self.book.pictures or name == self.view else look.faint
                faces.put(self._small(name, pen.px(FACE), k), 27, y)
                self._home(faces, look, y, name)
        ends = self.slid > 0, self.slid < self._side(1e9)
        for on, y0, name, turn in ((ends[0], 0, "up", True), (ends[1], H - FACES - 30, "down", False)):
            if on:      # 더 있다는 표시. 끝으로 갈수록 바탕색에 묻힌다
                veil = Image.linear_gradient("L").resize((part.width, pen.px(30)))
                veil = veil.transpose(Image.FLIP_TOP_BOTTOM) if turn else veil
                solid = Image.new("RGBA", veil.size, look.side)
                solid.putalpha(veil)
                part.alpha_composite(solid, (0, part.height - veil.height if y0 else 0))
                faces.icon(27, 9 if turn else H - FACES - 10, name, 14, look.icon)
        pen.img.alpha_composite(part, (0, top))
        for y, key, sign in ((26.5, FAVORITES, "star"), (71, RECENT, "clock")):
            self._item(pen, look, y, key)
            if key == FAVORITES and self.view == key:
                pen.icon(27, y, "starred", 23, GOLD, BROWN)
            else:
                pen.icon(27, y, sign, 23, look.accent if self.view == key else look.icon)
            self._home(pen, look, y, key)
        pen.d.rectangle((pen.px(12), pen.px(97), pen.px(42), pen.px(97) + max(1, pen.px(1)) - 1), look.line)

    def _cells(self, pen: Pen, look: Look) -> None:
        over = None if self.drag else self._over()
        pins = self.book.pins(self.view) if self.view != RECENT else []
        for i, one in enumerate(self.moved(self.items)):
            b = self.cell(i)
            if b[3] <= HEAD or b[1] >= H:
                continue
            if one == self.drag:
                pen.box((b[0] + 3, b[1] + 3, b[2] - 3, b[3] - 3), 9, None, look.accent, 1.5)
                continue
            on = over is not None and over[0] in ("one", "star", "pin one") and over[1] == one
            if on:
                pen.box(b, 9, look.over, look.accent, 1.5)
            pen.put(self._small(one, pen.px(CELL - 6)), (b[0] + b[2]) / 2, (b[1] + b[3]) / 2)
            if on:
                x, y = b[0] + 14, b[1] + 14
                pen.box((x - 11, y - 11, x + 11, y + 11), 11, look.panel, look.accent if over[0] == "star" else look.line)
                if one in self.book.favorites:
                    pen.icon(x, y, "starred", 16, GOLD, BROWN)
                else:
                    pen.icon(x, y, "star", 16, look.icon)
                if self.view != RECENT:
                    x += STAR
                    pen.box((x - 11, y - 11, x + 11, y + 11), 11, look.panel, look.accent if over[0] == "pin one" else look.line)
                    pen.icon(x, y, "pinned" if one in pins else "pin", 15, look.accent if one in pins else look.icon)
            elif one in pins:
                pen.box((b[2] - 19, b[1] + 2, b[2] - 2, b[1] + 19), 8.5, look.picked)
                pen.icon(b[2] - 10.5, b[1] + 10.5, "pinned", 11, look.accent)
        most = self._down(1e9)
        if most:
            room = H - HEAD - 12
            tall = room * (H - HEAD) / (most + H - HEAD)
            y = HEAD + 6 + (room - tall) * self.down / most
            pen.box((370, y, 373.5, y + tall), 1.5, look.bar)
        if not self.items:
            self._empty(pen, look)

    def _empty(self, pen: Pen, look: Look) -> None:
        mid = (SIDE + W) / 2
        if self.view not in (FAVORITES, RECENT):
            pen.put(self._small(self.view, pen.px(96), .6), mid, 160)
            pen.text(mid, 238, f"{self.book.title(self.view)} 이모티콘은 아직 없어요", 15, look.text, True)
            pen.text(mid, 265, "그림이 나오면 여기에 보여요.", 13, look.quiet)
            return
        star = self.view == FAVORITES
        pen.icon(mid, 165, "star" if star else "clock", 62, look.bar)
        pen.text(mid, 223, "아직 즐겨찾기가 없어요" if star else "아직 쓴 이모티콘이 없어요", 15, look.text, True)
        for y, s in ((251, "이모티콘에 마우스를 올리고"), (271, "왼쪽 위 별을 누르면 여기에 모여요.")) if star else ((251, "이모티콘을 누르면 여기에 모여요."),):
            pen.text(mid, y, s, 13, look.quiet)
        over = self.at and inside(*self.at, self.cta())
        pen.box(self.cta(), 8, look.picked, look.accent if over else None)
        pen.text(mid, 314, f"{self.book.with_pictures()} 보러 가기", 13, look.accent, True)

    def _head(self, pen: Pen, look: Look) -> None:
        pen.d.rectangle((pen.px(SIDE), 0, pen.img.width, pen.px(HEAD) - 1), look.panel)
        over = self._over()
        name = {FAVORITES: "즐겨찾기", RECENT: "최근 쓴 것"}.get(self.view) or self.book.title(self.view)
        wide = pen.text(SIDE + 12, 24, name, 15, look.text, True, "lm")
        if self.sized():
            if wide < 78:       # 글자 칸과 겹치면 개수는 뺀다
                pen.text(SIDE + 20 + wide, 24.5, str(len(self.items)), 13, look.quiet, anchor="lm")
            on = self.book.text
            pen.box(TEXT, 7, look.accent if on else look.panel, look.accent if on or over == ("text", None) else look.line)      # 색칠돼 있으면 켠 것
            pen.text(191, 24, "글자", 12, look.panel if on else look.quiet, on)
            pen.box(SIZE, 7, look.box)
            for i, (word, size) in enumerate(SIZES.items()):
                x = SIZE[0] + i * 40
                on = self.book.size == size
                if on:
                    pen.box((x + 1, 12, x + 39, 36), 6, look.chosen)
                pen.text(x + 20, 24, word, 12, look.text if on or over == ("size", size) else look.quiet, on)
        if self.pinned or over == ("pin", None):
            pen.box(PIN, 7, look.picked if self.pinned else look.over)
        pen.icon(355, 24, "pinned" if self.pinned else "pin", 20, look.accent if self.pinned else look.icon)


@lru_cache(maxsize=8)
def shadow(w: int, h: int, e: int, scale: float, dark: bool) -> Image.Image:
    a = Image.new("L", (w + 2 * e, h + 2 * e))
    a.paste(rounded(w, h, 11 * scale, "#ffffff", None, 0).getchannel("A").point(lambda v: v * (110 if dark else 56) // 255), (e, e + round(2 * scale)))
    out = Image.new("RGBA", a.size, "#000000" if dark else "#1a1f3a")
    out.putalpha(a.filter(ImageFilter.GaussianBlur(e / 3)))
    return out


def button(face: Image.Image, scale: float, size: int, dark: bool, on: bool) -> Image.Image:
    """입력칸의 작은 버튼. 메뉴가 열려 있으면 켜진 색."""
    look = DARK if dark else LIGHT
    px = round(size * scale)
    img = rounded(px, px, 7 * scale, look.picked if on else look.panel, look.accent if on else look.line, max(1, round(scale))).copy()
    face = face.convert("RGBA")
    r = round((size - 5) * scale) / max(face.size)
    face = face.resize((max(1, round(face.width * r)), max(1, round(face.height * r))), Image.LANCZOS)
    img.alpha_composite(face, ((px - face.width) // 2, (px - face.height) // 2))
    return img
