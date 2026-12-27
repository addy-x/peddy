"""The pet's window: it walks on the top edge of the taskbars or flies over it. Click it for the quotas or the time; drag it to put it elsewhere.

How it moves is in motion.py, how it looks in figure.py, where it can be in ground.py. What it says is App.items, and
the item with the least energy sets its pace.
"""
from __future__ import annotations

import ctypes
import logging
import random
import time
import tkinter as tk
from ctypes import wintypes

from PIL import ImageDraw

from . import art, theme
from .bubble import Bubble, Card, Line, lowest
from .figure import DOT, ROUND, SHOWN, Figure
from .ground import Track, strips
from .motion import GROUNDED, JUMP, RISING, STRIDE, STRIDES, STROLL, TRICKS, Motion, Pose, speed
from .win import Space, Sprite, away_seconds, keep_above_taskbar, monitors, pixels

FRAME_MS = 22
REST_FRAME_MS = 100      # asleep or not seen
SIZE = (60, 42)          # the character fits in this, at size 1
LARGER = {"Hugo": 1.5}   # times that: upright and narrow, it looked smaller than the others
GROWN = {1: 1, 2: 1.5, 3: 2}   # size in the tray menu -> times that
ROOM = 11                # how high it hops or flies over the taskbar
SINK = 5                 # how far one that walks stands into the taskbar, so that it does not seem to float
DRAG_PX = 5              # mouse movement that turns a click into a drag
CARD_LEAST_S = 5         # news stays this long before the next one may take its place
AWAY_S = 180             # it sleeps while nobody has used the computer for this long
KEPT, KEPT_BYTES = 500, 60_000_000   # how many drawings are kept in memory, fewer of a large pet

log = logging.getLogger("peddy")


class PetWindow:
    """`app` is the App: it gives the items, scale, fonts, theme and settings."""

    motion: Motion | None = None      # until it is on the screen

    def __init__(self, app, pet: art.Pet, hue: float | None = None) -> None:
        self.app, self.pet, self.sprite = app, pet, None
        self.sink = 1 if pet.flies else SINK
        self.grown = GROWN[app.size()]
        self.dress(self.figure_in(hue))
        self.bubble: Bubble | None = None
        self.card: Card | None = None
        self.news: list[tuple[Line, float, bool]] = []    # what to say, until when, and whether you must be there
        self.held: dict | None = None
        self.space: Space | None = None    # while it is held
        self.job = None
        self.seen, self.sleepy = True, False
        self.last = self.looked = self.raised = 0.0
        self.top = top = tk.Toplevel(app.root)
        try:
            top.overrideredirect(True)
            top.attributes("-topmost", True)
            top.geometry(f"{self.side}x{self.side}+0+-{4 * self.side}")  # off screen until the first frame
            top.config(cursor="hand2")
            top.bind("<ButtonPress-1>", self.press)
            top.bind("<B1-Motion>", self.drag)
            top.bind("<ButtonRelease-1>", self.release)
            top.bind("<ButtonRelease-3>", lambda e: self.click(full=True))
            top.update_idletasks()
            self.sprite = Sprite(top, self.side, self.side)
            self.track = Track(self.find_strips())
            left, _, right, bottom = monitors()[0]
            main = self.track.nearest((left + right) / 2, bottom)   # starts on the main monitor
            place = app.stays_at()
            if place is None:
                place = main / app.s + random.uniform(-300, 300)
            place /= self.grown
            ours = pet.path.parent == art.BUILT_IN
            self.motion = Motion(pet.flies, place, TRICKS.get(pet.name, JUMP)
                                 if ours else JUMP, self.figure.beat,
                                 crawls=pet.crawls, shows=len(self.figure.shows),
                                 stride=STRIDES.get(pet.name, STRIDE) if ours else STRIDE,
                                 stroll=STROLL.get(pet.name, 1) if ours else 1, drawn=len(self.figure.moves) > ROUND, newer=self.figure.newer,
                                 grounded=GROUNDED.get(pet.name, ()) if ours else (), rising=RISING.get(pet.name, ()) if ours else ())
            self.teach()
            self.look()
        except Exception:
            top.destroy()
            raise
        self.step()

    @property
    def s(self) -> float:
        """Pixels for one of motion.py. They grow with the pet, so its steps, jumps and tricks fit its size."""
        return self.app.s * self.grown

    def resize(self) -> None:
        """Another size, picked in the tray menu. It stays where it is."""
        before, self.grown = self.grown, GROWN[self.app.size()]
        if self.bubble:
            self.bubble.close()
        self.motion.scale(before / self.grown)
        self.dress(self.figure_in(self.app.hue()))

    def figure_in(self, hue: float | None) -> Figure:
        p, own = lambda v: self.app.px(v * self.grown), LARGER.get(self.pet.name, 1) if self.pet.path.parent == art.BUILT_IN else 1
        pet = self.app.dressed(self.pet)
        return Figure(pet, p(SIZE[0] * own), p(SIZE[1] * own), hue, p(DOT) if self.app.dots() else 0)

    def dress(self, figure: Figure) -> None:
        """Another colour, coat or outfit. A coat is another drawing, so it may need a window of another size."""
        self.app.worn = figure.wears
        if self.sprite and figure.side != self.side:
            old, self.sprite = self.sprite, Sprite(self.top, figure.side, figure.side)
            old.close()
            self.top.geometry(f"{figure.side}x{figure.side}")
        self.figure, self.side = figure, figure.side
        if self.motion:
            self.teach()
        self.frames: dict[tuple, bytes] = {}
        self.kept = min(KEPT, max(60, KEPT_BYTES // (4 * self.side ** 2)))

    def teach(self) -> None:
        """The tricks of the figure it has now."""
        f = self.figure
        self.motion.learn(len(f.shows), f.newer, len(f.shows[-1]) if f.newer else SHOWN)

    # ---- where it is ---------------------------------------------------------------------------

    def find_strips(self) -> list:
        bars = []
        for name in ("Shell_TrayWnd", "Shell_SecondaryTrayWnd"):
            hwnd = None
            while hwnd := self.sprite.u.FindWindowExW(None, hwnd, name, None):
                bars.append(self.rect_of(hwnd))
        return strips(monitors(), [b for b in bars if b])

    def look(self) -> None:
        """Where the taskbars are, whether something fills the pet's screen, and whether you are there. Twice a
        second is enough."""
        found = self.find_strips()
        if found != self.track.strips:   # a monitor came or went, or a taskbar moved: stay where it was
            x, ground, *_ = self.track.at(self.motion.x * self.s)
            self.track = Track(found)
            self.motion.x, self.motion.goal = self.track.nearest(x, ground) / self.s, None
        area = self.track.at(self.motion.x * self.s)[2].area
        front = self.sprite.u.GetForegroundWindow()
        name = ctypes.create_unicode_buffer(64)
        self.sprite.u.GetClassNameW(front, name, 64)
        r = self.rect_of(front)
        full = bool(r) and r[0] <= area[0] and r[1] <= area[1] and r[2] >= area[2] and r[3] >= area[3]
        self.seen = not full or name.value in ("Progman", "WorkerW", "Shell_TrayWnd")  # the desktop fills it too
        self.sleepy = away_seconds() > AWAY_S

    def rect_of(self, hwnd) -> tuple[int, int, int, int] | None:
        r = wintypes.RECT()
        return (r.left, r.top, r.right, r.bottom) if hwnd and self.sprite.u.GetWindowRect(hwnd, ctypes.byref(r)) else None

    # ---- each frame ----------------------------------------------------------------------------

    def step(self) -> None:
        """One frame; an error in it is logged, and the next one still comes."""
        now = time.perf_counter()
        dt, self.last = min(0.1, now - self.last), now
        try:
            self.draw(now, dt)
            self.talk(dt)
        except Exception:  # noqa: BLE001 - one bad frame must not freeze the pet
            log.exception("pet")
        slow = not self.held and (not self.seen or self.motion.asleep)
        spent = round((time.perf_counter() - now) * 1000)
        self.job = self.top.after(REST_FRAME_MS if slow else max(1, FRAME_MS - spent), self.step)

    def draw(self, now: float, dt: float) -> None:
        if now - self.looked > 0.5:
            self.looked = now
            self.look()
        if self.held and self.space and self.space.pressed():
            self.pin()
        if self.held and self.held["moving"]:
            x, middle, pose = self.follow_mouse(dt)
        else:
            x, middle, pose = self.live(dt)
        self.x, self.head = round(x), round(middle - self.figure.height / 2)
        self.sprite.show(round(x - self.side / 2), round(middle - self.side / 2), self.picture(pose), self.seen)
        if self.seen and now - self.raised > 0.1:
            self.raised = now
            keep_above_taskbar(self.sprite.hwnd)

    def live(self, dt: float) -> tuple[float, float, Pose]:
        s, half = self.s, self.figure.width / 2
        pace = speed(lowest(self.app.items)) * self.app.pace("pet_pace") / self.grown ** 0.5   # a large one takes slower steps
        pose = self.motion.step(dt, pace, half / s, (self.track.length - half) / s,
                                ROOM, still=self.bubble is not None or self.held is not None,
                                sleep=self.sleepy or self.app.sleeping, stay=self.app.stays_at() is not None)
        x, ground, strip = self.track.at(self.motion.x * s)
        self.area, self.roof = strip.area, round(ground - self.figure.height - self.figure.hat - (ROOM + 5) * s)
        return x + (pose.x - self.motion.x) * s, ground + (self.sink - pose.up) * s - self.figure.height / 2, pose

    def picture(self, pose: Pose) -> bytes:
        n = lambda v, steps: round(v * steps) % steps / steps
        asleep, steps = pose.look == "sleep", len(self.figure.moves)
        shown = len(self.figure.shows[int(pose.look[4:])]) if pose.look.startswith("show") else 0
        phase = n(pose.phase, 16) if asleep else (int(pose.phase * shown) + 0.5) / shown if shown else \
            int(pose.phase * steps) % steps / steps
        face = round(pose.face * 10) / 10
        high = round(pose.high * 40) / 40
        key = (pose.look, phase, face, pose.lean, high)
        if key not in self.frames:
            if len(self.frames) >= self.kept:
                self.frames.pop(next(iter(self.frames)))
            img = self.figure.picture(pose.look, phase, face, pose.lean, high)
            if asleep:
                self.snore(img, phase, 1 if face > 0 else -1)
            self.frames[key] = pixels(img)
        return self.frames[key]

    def snore(self, img, doze: float, way: int) -> None:
        """Two z's that rise from its head and fade."""
        p, d = lambda v: self.app.px(v * self.grown), ImageDraw.Draw(img)
        for u in (doze, (doze + 0.5) % 1):
            size, fade = p(3 + 3 * u), round(255 * min(1, 5 * u, 3 * (1 - u)))
            x = img.width / 2 + way * (self.figure.width * 0.3 + p(9) * u)
            y = img.height / 2 - self.figure.height * 0.05 - p(13) * u
            z = [(x, y), (x + size, y), (x, y + size), (x + size, y + size)]
            d.line([(a + 1, b + 1) for a, b in z], fill=(0, 0, 0, fade // 2), width=max(1, p(1.6)))
            d.line(z, fill=(255, 255, 255, fade), width=max(1, p(1.6)))

    # ---- mouse ---------------------------------------------------------------------------------

    def press(self, e) -> None:
        x, y = self.top.winfo_pointerxy()
        middle = self.head + self.figure.height / 2
        self.held = {"at": (x, y), "grip": (self.x - x, middle - y), "moving": False, "x": x, "pull": 0.0}
        self.let_go_of_space()
        self.space = Space()

    def let_go_of_space(self) -> None:
        if self.space:
            self.space.close()
            self.space = None

    def pin(self) -> None:
        """Space while you hold it: it comes down right here and stays, or if it stayed already it may go about again."""
        on = self.app.stays_at() is None
        if self.held["moving"]:
            self.release(None)
        self.held = None
        self.let_go_of_space()
        self.app.set_staying(on)
        self.announce(Line("제자리에 두기", "이제 여기 있을게요" if on else "다시 돌아다닐게요", ("#0068d9", "#4da3ff")))

    def drag(self, e) -> None:
        x, y = self.top.winfo_pointerxy()
        if self.held and not self.held["moving"]:
            far = abs(x - self.held["at"][0]) + abs(y - self.held["at"][1])
            if far >= self.app.px(DRAG_PX):
                self.held["moving"] = True
                if self.bubble:
                    self.bubble.close()

    def follow_mouse(self, dt: float) -> tuple[float, float, Pose]:
        h, (x, y) = self.held, self.top.winfo_pointerxy()
        if dt:
            h["pull"] += ((x - h["x"]) / dt / self.app.s - h["pull"]) * min(1, 8 * dt)
        h["x"] = x
        h["now"] = (x + h["grip"][0], y + h["grip"][1])
        return *h["now"], self.motion.hang(dt, h["pull"])

    def release(self, e) -> None:
        held, self.held = self.held, None
        self.let_go_of_space()
        if not held:
            return
        if not held["moving"]:
            self.click()
            return
        s, (x, middle) = self.s, held.get("now", (self.x, self.head))
        feet = middle + self.figure.height / 2
        t = self.track.nearest(x, feet)
        place, ground, *_ = self.track.at(t)
        self.motion.drop(t / s, (x - place) / s, 0)
        usual = self.live(0)[2].up          # where it would be there: the rest is the way down
        self.motion.off_up = (ground - feet) / s + self.sink - usual
        if self.app.stays_at() is not None:
            self.app.set_staying(True)      # here from now on

    def click(self, full: bool = False) -> None:
        """Open the bubble, or close it; the other button changes to the other bubble, if Claude has said something."""
        self.motion.wake()
        full = full and self.app.last_answer() is not None
        before = self.bubble.full if self.bubble else None
        if self.bubble:
            self.bubble.close()
        if before != full:
            if self.card:
                self.card.close()
            self.bubble = Bubble(self, full)
            if self.bubble.buttons:     # the new versions are in it: not once more after it
                self.drop_new_versions()

    # ---- talking -------------------------------------------------------------------------------

    def announce(self, line: Line, trick: bool = False, keep: float = 60) -> None:
        """Said as soon as the pet can be seen, but only within `keep` seconds. With a trick before it, or else once
        you are back at the computer."""
        self.news = [n for n in self.news if n[0].title != line.title]    # only the latest of each kind
        if line.colour == theme.NEW:
            self.drop_new_versions()
        self.news.append((line, time.monotonic() + keep, not trick))
        self.motion.wake()
        if trick:
            self.motion.do_trick()

    def drop_new_versions(self) -> None:
        self.news = [n for n in self.news if n[0].colour != theme.NEW]

    def talk(self, dt: float) -> None:
        """The news, one after the other."""
        busy = not self.seen or self.bubble or self.held or self.motion.off_up
        if self.bubble and not self.seen:
            self.bubble.close()
        self.news = [n for n in self.news if time.monotonic() <= n[1]]
        free = self.motion.trick_u is None and (not self.card or self.card.age >= CARD_LEAST_S)
        if self.news and free and not busy and not (self.news[0][2] and self.sleepy):
            if self.card:
                self.card.close()
            self.motion.wake()
            line = self.news.pop(0)[0]
            self.card = Card(self, line)
        if self.card:
            self.card.age += dt
            if busy or self.card.age >= self.card.seconds:
                self.card.close()
            else:
                self.card.follow()

    def close(self) -> None:
        self.let_go_of_space()
        for shown in (self.bubble, self.card):
            if shown:
                shown.close()
        if self.job:
            self.top.after_cancel(self.job)
        self.sprite.close()
        self.top.destroy()
