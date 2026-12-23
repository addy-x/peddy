"""The speech bubbles: Bubble with everything, after a click, and Card with one line, which the pet carries along."""
from __future__ import annotations

import logging
import os
import tkinter as tk
from dataclasses import dataclass, replace

from .motion import speed
from .sources.base import Item
from .win import clamp, only_show

log = logging.getLogger("peddy")

KEY = "#010203"          # see-through colour: the corners outside the bubble
BUBBLE_MS, READ_MS = 8000, 15000   # how long it stays; the second one with an answer to read in it
WIDE, CARD_WIDE = 270, 190   # a longer line is broken in the bubble, and runs through a card like on a news ticker
FULL_WIDE, FULL_MS = 420, 90000   # the bubble with a whole answer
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


def window(app) -> tuple[tk.Toplevel, tk.Canvas]:
    top = tk.Toplevel(app.root)
    top.withdraw()
    top.overrideredirect(True)
    top.attributes("-topmost", True)
    top.attributes("-transparentcolor", KEY)
    cv = tk.Canvas(top, bg=KEY, highlightthickness=0, bd=0)
    cv.pack()
    return top, cv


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
    """What all sources say, or with `full` the whole of Claude's last answer. Goes away by itself, or with a click on
    it or on the pet."""

    def __init__(self, owner, full: bool = False) -> None:
        self.owner, self.full = owner, full
        self.top, self.cv = window(owner.app)
        self.cv.bind("<ButtonPress-1>", lambda e: self.close())
        self.paint()
        self.top.deiconify()
        answered = len(owner.app.told()) > len(owner.app.items)
        self.job = self.top.after(FULL_MS if full else READ_MS if answered else BUBBLE_MS, self.close)

    def paint(self) -> None:
        """Also after every reading, so an open bubble keeps its numbers and theme up to date."""
        o, cv = self.owner, self.cv
        app, p, t = o.app, o.app.px, o.app.theme
        cv.delete("all")
        y, pad = p(10), p(12)
        items, wide = app.told() or [Item("Peddy", ("아직 들은 소식이 없어요",))], p(WIDE)
        if self.full:
            last, wide = items[-1], p(FULL_WIDE)
            items = [replace(last, lines=(last.full or "\n".join(last.lines),))]
        for n, item in enumerate(items):
            y += p(4) if y > p(10) else 0
            cv.create_text(pad, y, text=item.title, anchor="nw", font=app.font_b, fill=item.colour[t.dark], tags=f"item{n}")
            y += p(18)
            for line in item.lines:
                text = cv.create_text(pad, y, text=line, anchor="nw", font=app.font_s, fill=t.text, width=wide, tags=f"item{n}")
                if self.full:
                    self.fit(text, line, o.area[3] - o.area[1] - p(150))
                y = max(y + p(16), cv.bbox(text)[3])
            if item.opens:   # the click also closes the bubble
                cv.tag_bind(f"item{n}", "<ButtonPress-1>", lambda e, what=item.opens: start(what))
                cv.tag_bind(f"item{n}", "<Enter>", lambda e: cv.config(cursor="hand2"))
                cv.tag_bind(f"item{n}", "<Leave>", lambda e: cv.config(cursor=""))
        if speed(lowest(app.items)) == 0 and not self.full:
            cv.create_text(pad, y + p(4), text="다 써서 쉬고 있어요", anchor="nw", font=app.font_s, fill=t.low)
            y += p(20)
        width, height, tail = cv.bbox("all")[2] + pad, y + p(8), p(8)
        x, top = clamp(o.x - width // 2, o.head - p(6) - height - tail, width, height + tail, o.area)
        balloon(cv, app, width, height, max(p(18), min(o.x - x, width - p(18))))
        self.top.geometry(f"{width}x{height + tail}+{x}+{top}")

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
