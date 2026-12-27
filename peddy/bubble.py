"""The speech bubbles: Bubble, after a click, and Card with one line, which the pet carries along."""
from __future__ import annotations

import logging
import os
import time
import tkinter as tk
import tkinter.font as tkfont
from dataclasses import dataclass, replace
from itertools import groupby

from PIL import Image, ImageDraw, ImageTk

from . import ring, theme
from .motion import speed
from .sources.base import Item
from .win import clamp, only_show

log = logging.getLogger("peddy")

CLEAR = 0.88             # how solid a bubble is: what is behind shows a little, and the text can still be read
KEY = "#010203"          # see-through colour: the corners outside the bubble
BUBBLE_MS = 8000         # how long it stays
NEWS_MS = 15000          # with a new version in it: there are buttons to press
WIDE, CARD_WIDE = 270, 190   # a longer line is broken in the bubble, and runs through a card like on a news ticker
NEWS_WIDE, EDGE = 238, (56, 23)   # the least width with new versions in it, and the buttons at its right edge
AGAIN_S = 0.5            # after a press
BAR = 6                  # how high the bar of a download is
FULL_WIDE, FULL_MS = 420, 90000   # the bubble with a whole answer
RING = 32                # across, as in AI Battery
RUN = 45                 # pixels a second it runs, at the usual pace
WAIT_S, END_S = 1.5, 2.5 # it stands still before and after


@dataclass(frozen=True)
class Line:
    """What a Card shows."""
    title: str
    text: str
    colour: tuple[str, str]
    opens: str = ""      # what a click starts; without it clicks go to what is behind


def run(age: float, way: float, pace: float) -> float:
    """How far a running line has moved, of `way` in all."""
    return max(0.0, min(way, (age - WAIT_S) * pace))


def start(what: str) -> None:
    try:
        os.startfile(what)
    except OSError:   # not installed, or in another way
        log.exception("start %s", what)


def lowest(items: list[Item]) -> float | None:
    """The least energy among the items; None if none of them says."""
    found = [i.energy for i in items if i.energy is not None]
    return min(found) if found else None


def ink(left: float, colour: str, theme) -> str:
    """The colour of a gauge, with the same limits as in AI Battery."""
    return theme.low if left <= 0.10 else theme.warn if left <= 0.30 else colour


def window(app) -> tuple[tk.Toplevel, tk.Canvas]:
    top = tk.Toplevel(app.root)
    top.withdraw()
    top.overrideredirect(True)
    top.attributes("-topmost", True)
    top.attributes("-transparentcolor", KEY, "-alpha", CLEAR)
    cv = tk.Canvas(top, bg=KEY, highlightthickness=0, bd=0)
    cv.pack()
    return top, cv


def columns(need: list[int], wide: int) -> list[int]:
    """How wide each column gets: what it needs, or if that is too much, the widest ones share what is left."""
    widths, left = list(need), wide
    for done, k in enumerate(sorted(range(len(need)), key=need.__getitem__)):
        widths[k] = max(1, min(need[k], left // (len(need) - done)))
        left -= widths[k]
    return widths


def plate(width: int, height: int, r: int, colour: str, bg: str) -> Image.Image:
    """A button without its text, with smooth corners like the gauges."""
    k = ring.SS
    img = Image.new("RGB", (width * k, height * k), bg)
    ImageDraw.Draw(img).rounded_rectangle((0, 0, width * k - 1, height * k - 1), r * k, fill=colour)
    return img.resize((width, height), Image.LANCZOS)


def balloon(cv: tk.Canvas, app, width: int, height: int, tip: int) -> None:
    """The shape behind what is on the canvas, with its point at `tip`."""
    p, t = app.px, app.theme
    tail, r = p(8), p(10)
    corners = (1 + r, 1, 1 + r, 1, width - 1 - r, 1, width - 1 - r, 1, width - 1, 1, width - 1, 1 + r, width - 1, 1 + r,
               width - 1, height - r, width - 1, height - r, width - 1, height, width - 1 - r, height,
               width - 1 - r, height, 1 + r, height, 1 + r, height, 1, height, 1, height - r, 1, height - r,
               1, 1 + r, 1, 1 + r, 1, 1)
    body = cv.create_polygon(corners, smooth=True, fill=t.bg, outline=t.border, tags="shape")
    point = cv.create_polygon(tip - p(7), height - 1, tip, height + tail - 1, tip + p(7), height - 1, fill=t.bg, tags="shape")
    cv.create_line(tip - p(7), height, tip, height + tail - 1, tip + p(7), height, fill=t.border, tags="shape")
    cv.tag_lower(point)
    cv.tag_lower(body)
    cv.config(width=width, height=height + tail)


class Bubble:
    """The quotas or the time, with new versions of your apps above them, or with `full` the whole of Claude's last answer.
    Goes away by itself, or with a click on it or on the pet."""

    def __init__(self, owner, full: bool = False) -> None:
        self.owner, self.full, self.acted = owner, full, (-1.0, 0, 0)
        self.top, self.cv = window(owner.app)
        self.cv.bind("<ButtonPress-1>", self.press)
        self.paint()
        self.top.deiconify()
        self.job = self.top.after(FULL_MS if full else NEWS_MS if self.buttons else BUBBLE_MS, self.expire)

    def press(self, e) -> None:
        """On a button what it does, and the bubble stays if there is more to do in it. Anywhere else it closes. The second
        press of a double click does nothing: there may be another button by then."""
        now, near = time.monotonic(), self.owner.app.px(6)
        when, x, y = self.acted
        if now - when < AGAIN_S and abs(e.x - x) <= near and abs(e.y - y) <= near:
            return
        for (x0, y0, x1, y1), act in self.buttons:
            if x0 <= e.x < x1 and y0 <= e.y < y1:
                self.acted = now, e.x, e.y
                if act():
                    self.close()
                else:
                    self.cv.config(cursor="")       # the button may be gone, and tells no more that the mouse has left it
                    self.stay(NEWS_MS)
                    self.paint()
                return
        self.close()

    def stay(self, ms: int) -> None:
        self.top.after_cancel(self.job)
        self.job = self.top.after(ms, self.expire)

    def expire(self) -> None:
        """Its time is over. It stays while an update goes on in it, so that you see it end."""
        if not self.full and self.owner.app.working():
            self.stay(BUBBLE_MS)
        else:
            self.close()

    def paint(self) -> None:
        """Also after every reading, so an open bubble keeps its numbers and theme up to date."""
        o, cv = self.owner, self.cv
        app, p, t = o.app, o.app.px, o.app.theme
        cv.delete("all")
        self.images = []    # Tk does not keep pictures by itself
        self.buttons: list[tuple[tuple[int, int, int, int], object]] = []   # where they are, and what they do
        y, pad = p(10), p(12)
        items, wide = app.told() or [Item("Peddy", ("아직 들은 소식이 없어요",))], p(WIDE)
        last = app.last_answer() if self.full else None   # None: switched off while the bubble is open
        if last:
            items, wide = [replace(last, lines=(last.full or "\n".join(last.lines),))], p(FULL_WIDE)
        notices = [] if last else app.notices()
        at_the_edge, line_y = [], 0
        if notices:
            y, at_the_edge = (self.new_version if len(notices) == 1 else self.new_versions)(notices, pad, y)
            line_y = y + p(8)
            y = line_y + p(9)
        for n, item in enumerate(items):
            y += p(4) if n else 0
            x, end = pad, 0
            if item.gauge and not last:
                x, end = pad + self.gauge(pad, y + p(2), item) + p(10), y + p(RING + 4)
            cv.create_text(x, y, text=item.title, anchor="nw", font=app.font_b, fill=item.colour[t.dark], tags=f"item{n}")
            y += p(18)
            for line in item.lines:
                if last:
                    y = self.whole(line, pad, y, wide, y + o.area[3] - o.area[1] - p(108) - max(p(42), o.figure.height), f"item{n}")
                    continue
                text = cv.create_text(x, y, text=line, anchor="nw", font=app.font_s, fill=t.text, width=wide + pad - x, tags=f"item{n}")
                y = max(y + p(16), cv.bbox(text)[3])
            y = max(y, end)
            if item.opens:   # the click also closes the bubble
                cv.tag_bind(f"item{n}", "<ButtonPress-1>", lambda e, what=item.opens: start(what))
                cv.tag_bind(f"item{n}", "<Enter>", lambda e: cv.config(cursor="hand2"))
                cv.tag_bind(f"item{n}", "<Leave>", lambda e: cv.config(cursor=""))
        if speed(lowest(app.items)) == 0 and not last:
            cv.create_text(pad, y + p(4), text="다 써서 쉬고 있어요", anchor="nw", font=app.font_s, fill=t.low)
            y += p(20)
        width, height, tail = cv.bbox("all")[2] + pad, y + p(8), p(8)
        if notices:         # what reaches to the right edge, now that it is known where that is
            width = max(width, p(NEWS_WIDE) + 2 * pad)
            cv.create_line(pad, line_y, width - pad, line_y, fill=t.border)
            for draw in at_the_edge:
                draw(width - pad)
        x, top = clamp(o.x - width // 2, o.head - o.figure.hat - p(6) - height - tail, width, height + tail, o.area)
        balloon(cv, app, width, height, max(p(18), min(o.x - x, width - p(18))))
        self.top.geometry(f"{width}x{height + tail}+{x}+{top}")

    def new_version(self, notices, x: int, y: int) -> tuple[int, list]:
        """The one there is, with its buttons or how far its update is. Returns where that ends, and what is still to be drawn
        once the right edge is known."""
        app, t, notice = self.owner.app, self.owner.app.theme, notices[0]
        p, text, job, edge = app.px, x + app.px(50), app.job(notice.app), []
        self.icon(notice.app, x + p(2), y + p(2), p(32))
        going = job and job.active
        self.write(text, y, notice.going if going else notice.title, app.font_b, theme.NEW[t.dark])
        if going:
            self.write(text, y + p(18), f"{job.text}{self.hint(job)}", app.font_s, t.text)
            y += p(41)
            if job.phase in ("load", "install"):
                self.bar(text, y + p(4), p(154), job.part)
            if job.phase not in ("install", "done"):
                self.word(text + (p(164) if job.phase == "load" else 0), y, "취소", lambda: app.stop_update(notice.app))
            return y + p(18), []
        if job:
            self.write(text, y + p(18), f"{job.text}. 쓰던 버전은 그대로예요", app.font_s, t.low)
        else:
            self.write(text, y + p(18), notice.now, app.font_s, t.text)
        y += p(39)
        at = text
        if notice.can:
            self.button(at, y, p(74), p(25), "업데이트", True, lambda: app.update(notice.app))
            at += p(82)
        self.button(at, y, p(62), p(25), "다운로드", False, lambda: (start(notice.app.page), True)[1])
        self.word(at + p(74), y + p(5), "다음에", app.later)
        return y + p(25), []

    def new_versions(self, notices, x: int, y: int) -> tuple[int, list]:
        """The same for several: a line each, and one "다음에" for all."""
        app, cv, t = self.owner.app, self.cv, self.owner.app.theme
        p, text, wide, high = app.px, x + app.px(50), app.px(EDGE[0]), app.px(EDGE[1])
        title = self.write(x, y, f"새 버전이 {len(notices)}개 나왔어요", app.font_b, theme.NEW[t.dark])
        edge = [lambda right, y=y: self.word(right, y, "다음에", app.later, "ne")]
        self.reserve(cv.bbox(title)[2] + p(60), y)
        y += p(27)
        for notice in notices:
            job = app.job(notice.app)
            going, gap = job and job.active, p(6)
            self.icon(notice.app, x + p(4), y + p(4), p(28))
            name = self.write(text, y, f"{notice.app.name} {notice.new}", app.font_b, t.text)
            said = self.write(text, y + p(17), job.text if job else f"지금 {notice.old}", app.font_s,
                              t.low if job and not going else Item("", ()).colour[t.dark])
            room = 0
            if going:
                if job.phase in ("load", "install"):
                    room = 2 * wide + gap
                    end = p(34) if job.phase == "load" else 0
                    edge.append(lambda right, y=y, job=job, room=room, end=end:
                                self.bar(right - room, y + p(14), room - end, job.part))
                if job.phase not in ("install", "done"):
                    room = room or p(34)
                    edge.append(lambda right, y=y, of=notice.app: self.word(right, y + p(9), "취소", lambda: app.stop_update(of), "ne"))
            else:
                room = wide
                edge.append(lambda right, y=y, of=notice.app: self.button(
                    right - wide, y + p(5), wide, high, "다운로드", False, lambda: (start(of.page), False)[1]))
                if notice.can:
                    room += wide + gap
                    edge.append(lambda right, y=y, of=notice.app: self.button(
                        right - 2 * wide - gap, y + p(5), wide, high, "업데이트", True, lambda: app.update(of)))
            self.reserve(max(cv.bbox(name)[2], cv.bbox(said)[2]) + p(12) + room, y)
            y += p(38)
        return y - p(2), edge

    @staticmethod
    def hint(job) -> str:
        """What will be seen while it is installed."""
        if job.phase != "install":
            return ""
        return " · 잠깐 사라졌다 돌아와요" if job.app.name == "Peddy" else f" · {job.app.closing}" if job.app.closing else ""

    def write(self, x: int, y: int, words: str, font, fill: str, **more) -> int:
        return self.cv.create_text(x, y, text=words, **{"anchor": "nw", "font": font, "fill": fill, **more})

    def reserve(self, right: int, y: int) -> None:
        """Room for what is drawn at the right edge later, so that a long name makes the bubble wider."""
        self.cv.create_line(right - 1, y, right, y, fill=self.owner.app.theme.bg)

    def word(self, x: int, y: int, text: str, act, anchor: str = "nw") -> None:
        """A small button without a shape. `act` as in `button`; it takes a click a little around it too."""
        app, tag, room = self.owner.app, f"button{len(self.buttons)}", self.owner.app.px(5)
        shown = self.write(x, y, text, app.font_s, Item("", ()).colour[app.theme.dark], anchor=anchor, tags=tag)
        x0, y0, x1, y1 = self.cv.bbox(shown)
        self.pressed(tag, (x0 - room, y0 - room, x1 + room, y1 + room), act)

    def bar(self, x: int, y: int, wide: int, part: float) -> None:
        """A capsule filled from the left."""
        t, high = self.owner.app.theme, self.owner.app.px(BAR)
        img = ring.bar(high, wide, part, theme.NEW[t.dark], t.track, t.bg).transpose(Image.Transpose.ROTATE_270)
        self.images.append(ImageTk.PhotoImage(img, master=self.cv))
        self.cv.create_image(x, y, image=self.images[-1], anchor="nw")

    def icon(self, of, x: int, y: int, size: int) -> None:
        try:
            self.images.append(ImageTk.PhotoImage(of.icon(size, self.owner.app.theme.dark), master=self.cv))
            self.cv.create_image(x, y, image=self.images[-1], anchor="nw")
        except (OSError, KeyError):     # the picture is gone: the name says it too
            log.exception("picture of %s", of.name)

    def button(self, x: int, y: int, wide: int, high: int, text: str, main: bool, act) -> None:
        """`act` returns whether the bubble closes with it."""
        app, cv, t = self.owner.app, self.cv, self.owner.app.theme
        tag = f"button{len(self.buttons)}"
        self.images.append(ImageTk.PhotoImage(plate(wide, high, app.px(6), theme.NEW[t.dark] if main else t.track, t.bg), master=cv))
        cv.create_image(x, y, image=self.images[-1], anchor="nw", tags=tag)
        cv.create_text(x + wide // 2, y + high // 2, text=text, font=(app.font_b[0], app.font_s[1], *app.font_b[2:]),
                       fill=t.bg if main else t.text, tags=tag)
        self.pressed(tag, (x, y, x + wide, y + high), act)

    def pressed(self, tag: str, place: tuple[int, int, int, int], act) -> None:
        self.cv.tag_bind(tag, "<Enter>", lambda e: self.cv.config(cursor="hand2"))
        self.cv.tag_bind(tag, "<Leave>", lambda e: self.cv.config(cursor=""))
        self.buttons.append((place, act))

    def gauge(self, x: int, y: int, item: Item) -> int:
        """AI Battery's mark: the 5 hours as a ring with what is left in it, the week as a bar beside. Returns its width."""
        app, t = self.owner.app, self.owner.app.theme
        p, own, (five, week) = app.px, item.colour[t.dark], item.gauge
        size, wide, high = p(RING), p(4), p(24)
        colour = lambda left, base: base if left is None else ink(left, base, t)
        for at, img in ((0, ring.ring(size, p(4), five, colour(five, own), t.track, t.bg)),
                        (size + wide, ring.bar(wide, high, week, colour(week, own), t.track, t.bg))):
            self.images.append(ImageTk.PhotoImage(img, master=self.cv))
            self.cv.create_image(x + at, y + (size - img.height) // 2, image=self.images[-1], anchor="nw")
        n = item.mark or "-" if five is None else str(round(five * 100))
        self.cv.create_text(x + size // 2, y + size // 2, text=n, font=(app.font_b[0], 7 if n == "100" else 8, *app.font_b[2:]),
                            fill=t.warn if five is None and item.mark else colour(five, t.text))
        return size + 2 * wide

    def whole(self, answer: str, x: int, y: int, wide: int, lowest_y: int, tag: str) -> int:
        """All of an answer: text, and tables with their columns in line. Returns where it ends."""
        app, cv = self.owner.app, self.cv
        whole = True
        for table, lines in groupby(answer.split("\n"), lambda line: "\t" in line):
            if not whole or lowest_y - y < app.px(32):
                cv.create_text(x, y, text="…", anchor="nw", font=app.font_s, fill=app.theme.text, tags=tag)
                return y + app.px(16)
            if table:
                y, whole = self.table([line.split("\t") for line in lines], x, y + app.px(4), wide, lowest_y, tag)
                y += app.px(4)
                continue
            text = "\n".join(lines)
            shown = cv.create_text(x, y, text=text, anchor="nw", font=app.font_s, fill=app.theme.text, width=wide, tags=tag)
            self.fit(shown, text, lowest_y - y)
            y = max(y + app.px(16), cv.bbox(shown)[3])
        return y

    def table(self, rows: list[list[str]], x: int, y: int, wide: int, lowest_y: int, tag: str) -> tuple[int, bool]:
        """Returns where it ends, and whether all rows had room."""
        app, cv, gap = self.owner.app, self.cv, self.owner.app.px(14)
        count = max(map(len, rows))
        fonts = [tkfont.Font(root=app.root, font=f) for f in (app.font_b, app.font_s)]
        need = [max(fonts[n > 0].measure(row[k]) for n, row in enumerate(rows) if k < len(row)) + 2 for k in range(count)]
        widths = columns(need, wide - gap * (count - 1))
        for n, row in enumerate(rows):
            if lowest_y - y < app.px(32):
                return y, False
            at, end = x, y
            for cell, width in zip(row, widths):
                shown = cv.create_text(at, y, text=cell, anchor="nw", font=app.font_s if n else app.font_b,
                                       fill=app.theme.text, width=width, tags=tag)
                at, end = at + width + gap, max(end, cv.bbox(shown)[3])
            y = end + app.px(3)
            if n == 0:
                cv.create_line(x, y, x + sum(widths) + gap * (count - 1), y, fill=app.theme.border, tags=tag)
                y += app.px(4)
        return y, True

    def fit(self, text: int, line: str, high: int) -> None:
        """Leave out the end of an answer that is higher than the screen."""
        box = self.cv.bbox(text)
        while box[3] - box[1] > high and len(line) > 40:
            line = line[:int(len(line) * 0.93)]
            self.cv.itemconfigure(text, text=line + "…")
            box = self.cv.bbox(text)

    def close(self) -> None:
        self.owner.bubble = None
        self.top.after_cancel(self.job)
        self.top.destroy()


class Card:
    """One piece of news that moves along over the pet. A click starts what it is from, if there is something to start."""

    def __init__(self, owner, line: Line) -> None:
        self.owner, self.age = owner, 0.0
        app = owner.app
        p, t = app.px, app.theme
        self.top, self.cv = window(app)
        self.cv.create_text(p(11), p(7), text=line.title, anchor="nw", font=app.font_b, fill=line.colour[t.dark])
        text = self.cv.create_text(p(11), p(23), text=line.text, anchor="nw", font=app.font_s, fill=t.text)
        x0, y0, x1, y1 = self.cv.bbox(text)
        self.way, self.strip = max(0, x1 - x0 - p(CARD_WIDE)), None    # what does not fit
        self.pace = p(RUN) * app.pace("text_pace")
        self.seconds = WAIT_S + self.way / self.pace + END_S if self.way else 8 + len(line.text) / 12
        if self.way:   # a window of its own, so the text is cut off at its edges
            self.cv.delete(text)
            self.strip = tk.Canvas(self.cv, width=p(CARD_WIDE), height=y1 - y0, bg=t.bg, highlightthickness=0, bd=0)
            self.strip.create_text(0, 0, text=line.text, anchor="nw", font=app.font_s, fill=t.text, tags="text")
            self.cv.create_window(p(11), p(23), window=self.strip, anchor="nw")
        box = self.cv.bbox("all")
        self.width, self.height = box[2] + p(11), box[3] + p(6)
        self.tip = None
        self.follow()
        self.top.update_idletasks()
        only_show(self.top, through=not line.opens)
        if line.opens:
            for cv in filter(None, (self.cv, self.strip)):
                cv.config(cursor="hand2")
                cv.bind("<ButtonPress-1>", lambda e: (self.close(), start(line.opens)))
        self.top.deiconify()

    def follow(self) -> None:
        """At one height, so it does not hop along with the pet."""
        o, p = self.owner, self.owner.app.px
        if self.strip:
            self.strip.coords("text", -round(run(self.age, self.way, self.pace)), 0)
        high = self.height + p(8)
        x, y = clamp(o.x - self.width // 2, o.roof - high, self.width, high, o.area)
        tip = max(p(18), min(o.x - x, self.width - p(18)))
        if tip != self.tip:   # near the edge of the screen the point moves instead of the card
            self.tip = tip
            self.cv.delete("shape")
            balloon(self.cv, o.app, self.width, self.height, tip)
        self.top.geometry(f"{self.width}x{high}+{x}+{y}")

    def close(self) -> None:
        self.owner.card = None
        self.top.destroy()
