"""The pet: a small character that runs on the taskbar or flies over it. Click it for what it knows.

It reads nothing itself: App.items is what the sources (sources/) last said. The item with the least energy sets
the speed, and at 0 % the pet stops and rests.
"""
from __future__ import annotations

import ctypes
import logging
import math
import random
import tkinter as tk
from ctypes import wintypes
from dataclasses import dataclass

from PIL import Image

from . import art
from .sources.base import Item
from .win import Sprite, clamp, keep_above_taskbar, pixels, screen_area

FRAME_MS = 33
REST_FRAME_MS = 120
SIZE = (56, 40)          # the character fits in this; a Windows 11 taskbar is 48 high
ROOM = 14                # free space around it, for leaning
FAST, SLOW = 95, 14      # pixels a second with everything left, and with almost nothing left
HOP = 11                 # how high a runner jumps
HOPS = 2.4               # hops a second at full speed
OVER = 4                 # how far above the taskbar a flyer's lowest point is
LEAN_STEP = 3            # degrees; leaning is drawn in steps so the frames can be kept
BUBBLE_MS = 8000
KEY = "#010203"          # see-through colour: the corners outside the bubble

log = logging.getLogger("peddy")


# ---- what it does (no window here) ---------------------------------------------------------------

def lowest(items: list[Item]) -> float | None:
    """The least energy among the items; None if none of them says."""
    found = [i.energy for i in items if i.energy is not None]
    return min(found) if found else None


def speed(rem: float | None) -> float:
    """Pixels a second. 0 once the bubble would show 0 %."""
    if rem is None:
        return (FAST + SLOW) / 2
    return 0.0 if round(rem * 100) <= 0 else SLOW + (FAST - SLOW) * min(1.0, rem)


@dataclass(frozen=True)
class Pose:
    x: float          # the middle of the character
    up: float         # how far its feet are above the ground
    left: bool
    lean: int         # degrees, nose up is positive
    squash: float     # height, 1 = normal


class Motion:
    """Where the character is; `step` moves it on. Distances are in pixels at 100 % scaling."""

    def __init__(self, flies: bool, x: float, rng: random.Random | None = None) -> None:
        self.flies, self.x = flies, x
        self.rng = rng or random.Random()
        self.dir = self.rng.choice((-1, 1))
        self.t = 0.0        # a runner's hops so far, or a flyer's seconds in the air; slower at a low pace
        self.breath = 0.0
        self.height = 1.0   # 1 = flying, 0 = landed
        self.turn_in = self.rng.uniform(6, 16)

    def step(self, dt: float, pace: float, left: float, right: float, still: bool = False) -> Pose:
        """`pace` in pixels a second; `still` holds it in place, e.g. while its bubble is open."""
        resting = pace <= 0
        self.breath += dt
        self.height = max(0.0, self.height - dt) if resting else min(1.0, self.height + dt)
        part = dt * (0.45 + 0.55 * pace / FAST) * (1 if self.flies else HOPS)
        if self.flies or not (resting or still):
            self.t += part
        else:  # finish the hop, then stand
            self.t = min(math.ceil(self.t), self.t + part)
        if not resting and not still:
            self.turn_in -= dt
            if self.turn_in <= 0:
                self.dir, self.turn_in = -self.dir, self.rng.uniform(6, 16)
            self.x += self.dir * pace * dt
        if self.x <= left:
            self.x, self.dir = left, 1
        elif self.x >= right:
            self.x, self.dir = max(left, right), -1
        return self.pose(resting, still)

    def pose(self, resting: bool, still: bool) -> Pose:
        breathing = 1 + 0.03 * math.sin(self.breath * 2)
        if self.flies:
            if resting and self.height == 0:
                return Pose(self.x, 0, self.dir < 0, 0, 0.92 * breathing)
            t = self.t
            up = (6 + 5 * math.sin(t * 3.1) + 3 * math.sin(t * 1.3)) * self.height
            lean = 0 if still else 6 * math.cos(t * 3.1) - 3
            return Pose(self.x, up, self.dir < 0, step_of(lean), 1 + 0.06 * math.sin(t * 14))
        part = self.t % 1  # of one hop
        if part == 0 and (resting or still):
            return Pose(self.x, 0, self.dir < 0, 0, (0.9 if resting else 1) * breathing)
        up = 4 * part * (1 - part)
        landing = max(0.0, 1 - min(part, 1 - part) / 0.12)
        return Pose(self.x, HOP * up, self.dir < 0, step_of(12 * (0.5 - part) * 2 * (1 - landing)),
                    1 + 0.06 * up - 0.16 * landing)


def step_of(degrees: float) -> int:
    return round(degrees / LEAN_STEP) * LEAN_STEP


def place(area: tuple, work: tuple, bar: tuple | None) -> tuple[int, int, int, int]:
    """(left, right, ground, top of the taskbar) for the main screen. The ground is the bottom of the screen: a
    taskbar at the side, at the top or hidden leaves the pet there."""
    left, top, right, bottom = area
    if bar and bar[2] - bar[0] > bar[3] - bar[1] and bar[1] > (top + bottom) / 2 and bar[1] < bottom - 8:
        return left, right, min(bar[3], bottom), bar[1]
    return max(left, work[0]), min(right, work[2]), bottom, bottom


# ---- the window ----------------------------------------------------------------------------------

class PetWindow:
    """`app` is the App: it gives the items, scale, fonts and theme."""

    def __init__(self, app, pet: art.Pet) -> None:
        self.app, self.pet = app, pet
        p = app.px
        self.art = art.fit(art.load(pet), p(SIZE[0]), p(SIZE[1]))
        self.width, self.height = self.art.width + 2 * p(ROOM), self.art.height + 2 * p(ROOM)
        self.frames: dict[tuple, bytes] = {}
        self.bubble: Bubble | None = None
        self.frame = 0
        self.delay = FRAME_MS
        self.job = None
        self.seen = True
        self.top = top = tk.Toplevel(app.root)
        try:
            top.overrideredirect(True)
            top.attributes("-topmost", True)
            top.geometry(f"{self.width}x{self.height}+0+-{4 * self.height}")  # off screen until the first frame
            top.config(cursor="hand2")
            top.bind("<ButtonPress-1>", lambda e: self.click())
            top.update_idletasks()
            self.sprite = Sprite(top, self.width, self.height)
            self.look()
            left, right = self.span()
            self.motion = Motion(pet.flies, random.uniform(left, right))
        except Exception:
            top.destroy()
            raise
        self.step()

    def look(self) -> None:
        """Where the taskbar is, and whether something fills the whole screen. Twice a second is enough."""
        area, work = screen_area(0, 0), screen_area(0, 0, taskbar=False)  # (0, 0) is always on the main screen
        self.left, self.right, self.ground, self.bar = place(area, work, self.rect_of(
            self.sprite.u.FindWindowW("Shell_TrayWnd", None)))
        self.area = area
        front = self.sprite.u.GetForegroundWindow()
        name = ctypes.create_unicode_buffer(64)
        self.sprite.u.GetClassNameW(front, name, 64)
        r = self.rect_of(front)
        full = bool(r) and r[0] <= area[0] and r[1] <= area[1] and r[2] >= area[2] and r[3] >= area[3]
        self.seen = not full or name.value in ("Progman", "WorkerW", "Shell_TrayWnd")  # the desktop fills it too

    def rect_of(self, hwnd) -> tuple[int, int, int, int] | None:
        r = wintypes.RECT()
        return (r.left, r.top, r.right, r.bottom) if hwnd and self.sprite.u.GetWindowRect(hwnd, ctypes.byref(r)) else None

    def span(self) -> tuple[float, float]:
        """How far the middle of the character goes, at 100 % scaling."""
        half = self.art.width / 2
        return (self.left + half) / self.app.s, (self.right - half) / self.app.s

    def step(self) -> None:
        """One frame; an error in it is logged, and the next one still comes."""
        pace = 0.0
        try:
            pace = speed(lowest(self.app.items))
            self.draw(pace)
        except Exception:  # noqa: BLE001 - one bad frame must not freeze the pet
            log.exception("pet")
        quiet = not self.seen or (pace <= 0 and self.motion.height == 0)
        self.delay = REST_FRAME_MS if quiet else FRAME_MS
        self.job = self.top.after(self.delay, self.step)

    def draw(self, pace: float) -> None:
        every = lambda ms: self.frame % max(1, ms // self.delay) == 0
        self.frame += 1
        if every(500):
            self.look()
        pose = self.motion.step(self.delay / 1000, pace, *self.span(), still=self.bubble is not None)
        s, room = self.app.s, self.app.px(ROOM)
        # a runner's feet are in the taskbar. A flyer stays over it, and comes down to it to rest
        base = self.ground - self.app.px(2)
        if self.pet.flies:
            base -= (base - self.bar + self.app.px(OVER)) * self.motion.height
        self.x, self.feet = round(pose.x * s), round(base - pose.up * s)
        self.sprite.show(self.x - self.width // 2, self.feet - self.height + room, self.picture(pose), self.seen)
        if every(100) and self.seen:
            keep_above_taskbar(self.sprite.hwnd)
        if self.bubble and not self.seen:
            self.bubble.close()

    def picture(self, pose: Pose) -> bytes:
        tall = max(1, round(self.art.height * pose.squash))
        key = (pose.left, pose.lean, tall)
        if key not in self.frames:
            wide = max(1, round(self.art.width * (1 + (1 - pose.squash) * 0.6)))
            room = self.app.px(ROOM)
            img = Image.new("RGBA", (self.width, self.height))
            img.paste(self.art.resize((wide, tall), Image.LANCZOS), ((self.width - wide) // 2, self.height - room - tall))
            if pose.lean:
                img = img.rotate(pose.lean, Image.BICUBIC, center=(self.width / 2, self.height - room - tall / 2))
            if pose.left:
                img = img.transpose(Image.FLIP_LEFT_RIGHT)
            self.frames[key] = pixels(img)
        return self.frames[key]

    def click(self) -> None:
        if self.bubble:
            self.bubble.close()
        else:
            self.bubble = Bubble(self)

    def close(self) -> None:
        if self.bubble:
            self.bubble.close()
        if self.job:
            self.top.after_cancel(self.job)
        self.sprite.close()
        self.top.destroy()


class Bubble:
    """What the sources say, over the pet. Goes away by itself, or with a click on it or on the pet."""

    def __init__(self, owner: PetWindow) -> None:
        self.owner = owner
        self.top = top = tk.Toplevel(owner.app.root)
        top.withdraw()
        top.overrideredirect(True)
        top.attributes("-topmost", True)
        top.attributes("-transparentcolor", KEY)
        self.cv = tk.Canvas(top, bg=KEY, highlightthickness=0, bd=0)
        self.cv.pack()
        self.cv.bind("<ButtonPress-1>", lambda e: self.close())
        self.paint()
        top.deiconify()
        self.job = top.after(BUBBLE_MS, self.close)

    def paint(self) -> None:
        """Also after every reading, so an open bubble keeps its numbers and theme up to date."""
        o, cv = self.owner, self.cv
        app, p, t = o.app, o.app.px, o.app.theme
        cv.delete("all")
        y, pad = p(10), p(12)
        for item in app.items or [Item("Peddy", ("아직 들은 소식이 없어요",))]:
            y += p(4) if y > p(10) else 0
            cv.create_text(pad, y, text=item.title, anchor="nw", font=app.font_b, fill=item.colour[t.dark])
            y += p(18)
            for line in item.lines:
                cv.create_text(pad, y, text=line, anchor="nw", font=app.font_s, fill=t.text)
                y += p(16)
        if speed(lowest(app.items)) == 0:
            cv.create_text(pad, y + p(4), text="다 써서 쉬고 있어요", anchor="nw", font=app.font_s, fill=t.low)
            y += p(20)
        width, height, tail = cv.bbox("all")[2] + pad, y + p(8), p(8)
        x, top = clamp(o.x - width // 2, o.feet - o.art.height - p(6) - height - tail, width, height + tail, o.area)
        tip = max(p(18), min(o.x - x, width - p(18)))
        r = p(10)
        corners = (1 + r, 1, 1 + r, 1, width - 1 - r, 1, width - 1 - r, 1, width - 1, 1, width - 1, 1 + r, width - 1, 1 + r,
                   width - 1, height - r, width - 1, height - r, width - 1, height, width - 1 - r, height,
                   width - 1 - r, height, 1 + r, height, 1 + r, height, 1, height, 1, height - r, 1, height - r,
                   1, 1 + r, 1, 1 + r, 1, 1)
        body = cv.create_polygon(corners, smooth=True, fill=t.bg, outline=t.border)
        point = cv.create_polygon(tip - p(7), height - 1, tip, height + tail - 1, tip + p(7), height - 1, fill=t.bg)
        cv.create_line(tip - p(7), height, tip, height + tail - 1, tip + p(7), height, fill=t.border)
        cv.tag_lower(point)
        cv.tag_lower(body)
        cv.config(width=width, height=height + tail)
        self.top.geometry(f"{width}x{height + tail}+{x}+{top}")

    def close(self) -> None:
        self.owner.bubble = None
        self.top.after_cancel(self.job)
        self.top.destroy()
