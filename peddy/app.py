"""Peddy: a tray icon and one pet on the taskbar.

App reads the sources (sources/) every few seconds, keeps what they said in `items`, and owns the pet's window
(pet.py), which draws from it.
"""
from __future__ import annotations

import ctypes
import logging
import os
import queue
import sys
import threading
import tkinter as tk
import tkinter.font as tkfont
from ctypes import wintypes
from pathlib import Path
from datetime import date, datetime

from PIL import Image, ImageDraw, ImageFont

from . import art, autostart, figure, pet, sources, store, teams, theme, updates
from .bubble import Line, start
from .installer import BAD, SAID, Installer
from .sources.clock import hour_name
from .win import bitmap

APP_NAME = "Peddy"
READ_MS = 3000   # how often the sources and the picture folder are read
POLL_MS = 100    # how often clicks in the tray menu are picked up
SHIFT_MS = 6000  # the colour that changes by itself: how often, and by how many degrees
SHIFT = 12
PLAIN, SHIFTING = "원래 색", "저절로 바뀌기"
COLOURS = (PLAIN, *figure.COLOURS, SHIFTING)
BY_MONTH, BARE = "자동", "안 입음"      # in the menu of outfits, before those of art.OUTFITS

log = logging.getLogger("peddy")

# in the tray menu -> times the usual speed
FOLDER = "캐릭터 그림 폴더 열기…"
MENU_PET = 26    # size of the pictures in the character menu
GET = "다운로드"
PACES = {"아주 느리게": 0.5, "느리게": 0.7, "보통": 1, "빠르게": 1.5, "아주 빠르게": 2}


def fonts(root) -> tuple[tuple, tuple]:
    """(bold, small), in points: Tk makes those larger with the screen by itself, so they take no px()."""
    # Segoe UI has no Hangul, so Korean fell back to another face; use one that has both
    fams = set(tkfont.families(root))
    pick = lambda *names: next((n for n in names if n in fams), "")
    face = pick("Pretendard", "Pretendard Variable", "맑은 고딕") or "Malgun Gothic"
    bold = pick("Pretendard SemiBold", "Pretendard Variable SemiBold")
    return (bold, 9) if bold else (face, 9, "bold"), (face, 8)


class App:
    def __init__(self) -> None:
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except (AttributeError, OSError):
            pass
        self.root = tk.Tk()
        self.root.title(APP_NAME)
        self.root.withdraw()  # only the pet and its bubble are seen
        self.s = self.root.winfo_fpixels("1i") / 96
        self.font_b, self.font_s = fonts(self.root)

        self.settings = store.read_json(store.SETTINGS)
        self.theme = theme.current()
        self.items: list[sources.Item] = []
        self.answer: sources.Item | None = None   # what Claude said last
        self.pets = art.catalog()
        self.pet: pet.PetWindow | None = None
        self.notify = None        # set by the tray: fn(message, title)
        self.update_tray = None   # set by the tray: fn()
        self.jobs: queue.Queue = queue.Queue()
        self.sleeping = False     # put to bed in the tray menu
        self.shift = 0            # degrees the changing colour has gone
        self.hour = datetime.now().hour
        self.worn = ""            # the key of the outfit the pet was last drawn in
        self.day = date.today()
        self.updates = updates.Updates(self.call, self.changed)
        self.installer = Installer(self.call, self.updates, self.say, start)
        self.updates.replacing = lambda: self.installer.replacing
        self.teams = teams.Keeper()
        self.painted: tuple = ()  # Installer.state when the bubble was painted last
        self.unsaid: list[Line] = []    # how updates ended, until there is a pet to say it

        self.read()
        self.apply_pet()
        self.root.after(POLL_MS, self.poll)
        self.root.after(READ_MS, self.tick)
        self.root.after(SHIFT_MS, self.shift_colour)

    def px(self, v: float) -> int:
        return int(round(v * self.s))

    # ---- every few seconds ---------------------------------------------------------------------

    def read(self) -> None:
        self.items = sources.read_all()
        self.theme = theme.current()  # follows Windows while running

    def tick(self) -> None:
        """New readings, and pictures put in or taken out of the folder. An error in one round is logged and the
        next round still comes."""
        try:
            self.read()
            self.strike(datetime.now())
            self.change_clothes()
            self.tell()
            self.look_for_updates()
            found = art.catalog()
            if found != self.pets:
                self.pets = found
                self.apply_pet()
                self.changed()
            if self.pet and self.pet.bubble:
                self.pet.bubble.paint()
        except Exception:  # noqa: BLE001
            log.exception("tick")
        try:
            self.teams.tick(self.on("teams"))
        except Exception:  # noqa: BLE001
            log.exception("teams")
        self.root.after(READ_MS, self.tick)

    def strike(self, now: datetime) -> None:
        """On the hour the pet says so. After sleep mode only if it is still the first minute."""
        if now.hour != self.hour:
            self.hour = now.hour
            if now.minute == 0 and self.on("chime") and self.pet:
                self.pet.announce(Line("정각이에요", f"{hour_name(now.hour)}가 됐어요", ("#0068d9", "#4da3ff")), trick=True)

    def tell(self) -> None:
        """What has just happened: a quota has changed, Claude has said something. Kept for ten minutes if you are away."""
        for name, item in sources.read_news():   # also read while switched off, so that old news does not come later
            if name == "answers":
                self.answer = item
            if self.on(name) and self.pet:
                self.pet.announce(Line(item.title, "\n".join(item.lines), item.colour, item.opens), keep=600)

    def look_for_updates(self) -> None:
        self.updates.tick(self.on("updates"))
        self.installer.tick()
        by_hand, was = self.updates.installed_by_hand(), self.updates.outcome()
        if was:
            version, there, just_now = was
            self.say(updates.hello(updates.__version__, SAID) if there else
                     Line("Peddy를 업데이트하지 못했어요", "쓰던 버전으로 다시 켰어요", BAD))
            if just_now and not there:
                start(updates.PEDDY.page)
        elif by_hand and self.on("updates"):
            self.say(updates.hello(updates.__version__, SAID))
        while self.pet and self.unsaid:
            self.pet.announce(self.unsaid.pop(0), keep=600)
        if self.pet and self.on("updates") and (line := self.updates.to_say()):
            self.pet.announce(line, keep=updates.KEEP_S)

    def notices(self) -> list[updates.Notice]:
        """The new versions that the bubble shows after a click."""
        return self.updates.notices() if self.on("updates") else []

    def later(self) -> None:
        """All but what is being updated."""
        self.updates.later(self.installer.forget())

    def job(self, of: updates.App):
        return self.installer.job(of)

    def update(self, of: updates.App) -> None:
        self.installer.begin(of)

    def stop_update(self, of: updates.App) -> None:
        self.installer.cancel(of)

    def working(self) -> bool:
        return self.installer.active

    def say(self, line: Line) -> None:
        self.unsaid.append(line)

    def show_progress(self) -> None:
        state = self.installer.state()
        if state != self.painted:
            self.painted = state
            if self.pet and self.pet.bubble:
                self.pet.bubble.paint()

    def told(self) -> list[sources.Item]:
        """What the bubble shows after a click: the quotas (a gauge marks them, also one that needs a new sign-in), or
        without any the rest, which is the time."""
        return [i for i in self.items if i.gauge] or self.items

    def last_answer(self) -> sources.Item | None:
        """What the bubble shows after a right click, if Claude has said something and it may be shown."""
        return self.answer if self.on("answers") else None

    def poll(self) -> None:
        try:
            if show_asked():
                self.set_shown(True)
            while not self.jobs.empty():
                self.jobs.get()()
            self.show_progress()
            if quit_asked():
                self.quit(now=True)
                return
        except Exception:  # noqa: BLE001 - one bad round must not freeze the menu
            log.exception("poll")
        self.root.after(POLL_MS, self.poll)

    def call(self, fn) -> None:
        """From the tray thread: run fn on the Tk thread."""
        self.jobs.put(fn)

    # ---- the pet -------------------------------------------------------------------------------

    def shown(self) -> bool:
        return self.settings.get("shown", True) is not False

    def pet_name(self) -> str:
        """The picked character, or the default one if its picture is gone."""
        name = self.settings.get("pet")
        if name not in self.pets and isinstance(name, str):
            name = art.OLD_NAMES.get(name)
        return name if name in self.pets else art.DEFAULT

    def on(self, name: str) -> bool:
        """'usage' (when a quota changes), 'chime' (on the hour), 'answers' (of Claude), 'updates' (new versions) and 'teams' (the
        emoticons in Teams); all are on until you turn them off."""
        return self.settings.get(name, True) is not False

    def flip(self, name: str) -> None:
        self.settings[name] = not self.on(name)
        self.save()

    def colour(self) -> str:
        name = self.settings.get("colour")
        return name if name in self.colours() else PLAIN

    def colours(self) -> tuple[str, ...]:
        """What the colour menu offers for the picked pet."""
        return PLAIN, *art.coats(self.pets.get(self.pet_name())), *COLOURS[1:]

    def hue(self) -> float | None:
        return self.shift if self.colour() == SHIFTING else figure.COLOURS.get(self.colour())

    def wardrobe(self) -> str:
        """What is picked in the menu of outfits. One picked by hand is for this month only; wearing none stays."""
        name = self.settings.get("outfit")
        if name == BARE or name in tuple(art.OUTFITS) and self.settings.get("outfit_month") == f"{date.today():%Y-%m}":
            return name
        return BY_MONTH

    def pick_outfit(self, name: str) -> None:
        self.settings.update(outfit=name, outfit_month=f"{date.today():%Y-%m}")
        self.change_clothes()
        self.save()

    def has(self, outfit: str) -> bool:
        """Whether there are drawings of the picked pet in this outfit."""
        coat = art.coated(self.pets[self.pet_name()], self.colour())
        return art.dressed(coat, outfit) is not coat

    def dressed(self, pet: art.Pet) -> art.Pet:
        """The pet as it is now: in its coat, and in the outfit picked or that of the month if there are drawings of it."""
        pet, picked = art.coated(pet, self.colour()), self.wardrobe()
        return art.dressed(pet, art.of_the_day(pet, date.today()) if picked == BY_MONTH else picked)

    def change_clothes(self) -> None:
        """When another outfit is picked, or a new day or month brings one."""
        new, self.day = date.today() != self.day, date.today()
        if self.pet and self.dressed(self.pet.pet).wears != self.worn:
            self.pet.dress(self.pet.figure_in(self.hue()))
            new = True
        if new:
            self.changed()      # the menu shows what is picked

    def dots(self) -> bool:
        return self.settings.get("style") == "dots"

    def pace(self, what: str) -> float:
        """How many times the usual speed: 'pet_pace' of the pet, 'text_pace' of a long line in its card."""
        return PACES.get(self.settings.get(what), 1)

    def pick_pace(self, what: str, name: str) -> None:
        self.settings[what] = name
        self.save()

    def size(self) -> int:
        """1 to 3, a key of pet.GROWN."""
        n = self.settings.get("size")
        return n if type(n) is int and n in pet.GROWN else 1

    def pick_size(self, n: int) -> None:
        self.settings["size"] = n
        if self.pet:
            self.pet.resize()
        self.save()

    def pick_style(self, name: str) -> None:
        self.settings["style"] = name
        if self.pet:   # another size of window
            self.pet.close()
            self.pet = None
        self.save()

    def pick_colour(self, name: str) -> None:
        self.settings["colour"] = name
        if self.pet:
            self.pet.dress(self.pet.figure_in(self.hue()))
        self.save()

    def shift_colour(self) -> None:
        """The next colour is prepared in another thread, so the pet does not stutter."""
        self.root.after(SHIFT_MS, self.shift_colour)
        shown = self.pet
        if self.colour() != SHIFTING or not shown or not shown.seen or shown.motion.asleep:
            return
        self.shift = (self.shift + SHIFT) % 360
        hue, size, worn = self.shift, self.size(), self.worn

        def prepare() -> None:
            made = shown.figure_in(hue)
            self.call(lambda: self.pet is shown and self.colour() == SHIFTING and self.size() == size
                      and self.worn == worn and shown.dress(made))
        threading.Thread(target=prepare, daemon=True).start()

    def do_trick(self) -> None:
        self.sleeping = False
        if self.pet:
            self.pet.motion.do_trick()
        self.changed()

    def set_sleeping(self, on: bool) -> None:
        self.sleeping = on
        if self.pet and not on:
            self.pet.motion.wake()
        self.changed()

    def stays_at(self) -> float | None:
        """Where on the taskbar the pet has to stay, or None if it may go anywhere."""
        x = self.settings.get("stay")
        return x if isinstance(x, (int, float)) and not isinstance(x, bool) else None

    def set_staying(self, on: bool) -> None:
        if on and not self.pet:
            return
        self.settings["stay"] = round(self.pet.motion.x * pet.GROWN[self.size()]) if on else None
        self.save()

    def set_shown(self, on: bool) -> None:
        self.settings["shown"] = on
        self.save()

    def pick_pet(self, name: str) -> None:
        """Picking a character also shows it."""
        self.settings.update(pet=name, shown=True)
        self.save()

    def save(self) -> None:
        store.save_settings(self.settings)
        self.apply_pet()
        self.changed()

    def changed(self) -> None:
        if self.update_tray:
            self.update_tray()

    def apply_pet(self) -> None:
        """Open, change or close the pet's window to match the settings."""
        want = self.pets.get(self.pet_name()) if self.shown() else None
        if self.pet and self.pet.pet != want:
            self.pet.close()
            self.pet = None
        if want and not self.pet:
            try:
                self.pet = pet.PetWindow(self, want, self.hue())
            except Exception:  # noqa: BLE001 - a picture that cannot be used must not stop the app
                log.exception("pet %s", want.path)
                self.settings["shown"] = False
                if self.notify:
                    self.notify(f"{want.name} 그림을 열지 못했어요. 다른 캐릭터를 골라 주세요.", APP_NAME)

    def open_folder(self) -> None:
        art.OWN.mkdir(parents=True, exist_ok=True)
        os.startfile(art.OWN)

    def quit(self, now: bool = False) -> None:
        """Not while another app is being replaced: that ends first, which takes some seconds."""
        if self.pet:
            self.pet.close()
            self.pet = None
        if self.installer.replacing and not now:
            self.settings = {**self.settings, "shown": False}      # not saved: no pet until then
            self.root.after(500, self.quit)
        else:
            self.root.destroy()


# ---- tray --------------------------------------------------------------------------------------

def tray_image(app: App):
    """The picked pet in its colour and clothes, or the default one if its picture cannot be opened."""
    try:
        hue = None if app.colour() == SHIFTING else app.hue()
        return figure.icon(app.dressed(app.pets[app.pet_name()]), 64, hue)
    except (OSError, ValueError, KeyError):
        return art.icon(art.catalog((art.BUILT_IN,))[art.DEFAULT], 64)


def menu_line(text: str, names: list[str], picture: Image.Image | None, picked: bool, font, colour: tuple[int, int, int],
              gap: int) -> Image.Image:
    """A line of the character menu: a dot if it is the picked one, the name, and right of the longest name the picture."""
    side = picture.height if picture else 0
    at = round(max(map(font.getlength, names))) + 2 * gap
    wide = max(at + side, gap + round(max(font.getlength(text), font.getlength(FOLDER))) + 1)    # the same for all lines
    line = Image.new("RGBA", (wide, max(side, font.size + gap // 2)))
    if picture:
        line.paste(picture, (at, (line.height - side) // 2))
    if picked:   # drawn larger and made smaller, so it is round
        r = max(2, font.size // 5)
        dot = Image.new("L", (16 * r, 16 * r))
        ImageDraw.Draw(dot).ellipse((0, 0, 16 * r - 1, 16 * r - 1), fill=255)
        line.paste(colour, (r, line.height // 2 - r), dot.resize((2 * r, 2 * r), Image.LANCZOS))
    ImageDraw.Draw(line).text((gap, line.height / 2), text, font=font, fill=colour, anchor="lm")
    return line


def app_line(of: updates.App, bold, font, colour: tuple[int, int, int], px) -> Image.Image:
    """A line of the menu of apps to suggest: the picture, the name over what it does, and right where to get it."""
    size, gap, text = px(28), px(12), px(52) - px(12)
    dark = sum(colour) > 382        # light letters: a dark menu
    link = (102, 178, 255) if dark else (0, 98, 204)
    apps, arrow = updates.APPS[1:], px(7)
    wide = max(max(text + round(bold.getlength(a.name)) + gap + round(bold.getlength(GET)) + px(5) + arrow,
                   text + round(font.getlength(a.about))) for a in apps) + px(8)     # the same for all lines
    line = Image.new("RGBA", (wide, px(46)))
    d, (r, g, b) = ImageDraw.Draw(line), colour
    line.alpha_composite(of.icon(size, dark), (0, (line.height - size) // 2))
    d.text((text, px(15)), of.name, font=bold, fill=colour, anchor="lm")
    d.text((text, px(32)), of.about, font=font, fill=(r, g, b, 200), anchor="lm")
    end = wide - px(8) - arrow
    d.text((end - px(5), px(15)), GET, font=bold, fill=link, anchor="rm")
    k, top = 8, px(15) - arrow // 2     # an arrow out of the menu, drawn larger and made smaller
    pen, n = round(px(14) / 10 * k), arrow * k
    mask = Image.new("L", (n + pen, n + pen))
    a = ImageDraw.Draw(mask)
    h = pen // 2
    a.line((h, n + h, n + h, h), fill=255, width=pen)
    a.line((h + n // 5, h, n + h, h), fill=255, width=pen)
    a.line((n + h, 0, n + h, h + n - n // 5), fill=255, width=pen)
    mask = mask.resize((round(mask.width / k), round(mask.height / k)), Image.LANCZOS)
    line.paste(link, (end, top), mask)
    return line


def tray_icon(app: App, *args):
    """A pystray.Icon whose menu has a picture right of the name in every item that has a `pet` (None for a
    line without one), and a whole line of its own in one that has an `app`. Windows itself puts pictures only on the left,
    and drops the dot of the picked item for them, so the whole line is one picture."""
    import pystray
    from pystray._util import win32 as w
    kept: dict[tuple, int] = {}     # what was drawn, for as long as Peddy runs
    fonts = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "Fonts"

    def ink() -> tuple[int, int, int]:
        c = ctypes.windll.user32.GetSysColor(7)      # of text in menus
        return c & 255, c >> 8 & 255, c >> 16 & 255

    def suggestion(of: updates.App) -> int:
        if (of, ink()) not in kept:
            bold, font = (ImageFont.truetype(str(fonts / name), app.px(size)) for name, size in (("malgunbd.ttf", 12), ("malgun.ttf", 11)))
            kept[of, ink()] = bitmap(app_line(of, bold, font, ink(), app.px))
        return kept[of, ink()]

    def line(text: str, name: str | None, picked: bool) -> int:
        pet, hue, names = app.pets.get(name) and art.coated(app.pets[name], app.colour()), None if app.colour() == SHIFTING else app.hue(), tuple(app.pets)
        key = text, pet, hue, picked, names
        if key not in kept:
            try:
                picture = figure.recolour(art.icon(pet, app.px(MENU_PET)), hue) if pet else None
            except (OSError, ValueError):
                picture = None      # the name alone will do
            font = ImageFont.truetype(str(fonts / "malgun.ttf"), app.px(12))
            kept[key] = bitmap(menu_line(text, list(names), picture, picked, font, ink(), app.px(18)))
        return kept[key]

    class Icon(pystray.Icon):
        def _create_menu_item(self, descriptor, callbacks):
            item = super()._create_menu_item(descriptor, callbacks)
            if hasattr(descriptor, "pet") or hasattr(descriptor, "app"):
                try:
                    item.hbmpItem = suggestion(descriptor.app) if hasattr(descriptor, "app") else \
                        line(descriptor.text, descriptor.pet, bool(descriptor.checked))
                    item.fMask = item.fMask & ~w.MIIM_STRING | w.MIIM_BITMAP
                except OSError:     # no such font, or no bitmap: the usual item with the name
                    log.exception("menu picture")
            return item
    return Icon(*args)


def run_tray(app: App):
    import pystray

    def pet_item(name: str):
        item = pystray.MenuItem(name, lambda i, it: app.call(lambda: app.pick_pet(name)),
                                checked=lambda it: app.pet_name() == name, radio=True)
        item.pet = name
        return item

    def pet_items():  # asked again at every update of the menu, so new pictures show up
        yield from map(pet_item, list(app.pets))
        yield pystray.Menu.SEPARATOR
        folder = pystray.MenuItem(FOLDER, lambda i, it: app.call(app.open_folder))
        folder.pet = None
        yield folder

    def colour_item(name: str):
        return pystray.MenuItem(name, lambda i, it: app.call(lambda: app.pick_colour(name)),
                                checked=lambda it: app.colour() == name, radio=True)

    def outfit_item(name: str):
        return pystray.MenuItem(name, lambda i, it: app.call(lambda: app.pick_outfit(name)),
                                checked=lambda it: app.wardrobe() == name, radio=True,
                                enabled=lambda it: name in (BY_MONTH, BARE) or app.has(name))

    def style_item(text: str, name: str):
        return pystray.MenuItem(text, lambda i, it: app.call(lambda: app.pick_style(name)),
                                checked=lambda it: app.dots() == (name == "dots"), radio=True)

    def size_item(n: int):
        return pystray.MenuItem(str(n), lambda i, it: app.call(lambda: app.pick_size(n)),
                                checked=lambda it: app.size() == n, radio=True)

    def pace_menu(what: str) -> pystray.Menu:
        def item(name: str):
            return pystray.MenuItem(name, lambda i, it: app.call(lambda: app.pick_pace(what, name)),
                                    checked=lambda it: app.pace(what) == PACES[name], radio=True)
        return pystray.Menu(*map(item, PACES))

    def app_item(of: updates.App):
        item = pystray.MenuItem(f"{of.name}: {of.about}", lambda i, it: app.call(lambda: start(of.page)))
        item.app = of
        return item

    def app_items():    # those that are not installed; one that is goes away by itself
        yield pystray.MenuItem("다운로드해서 설치하면 저절로 켜져요", None, enabled=False)
        yield pystray.Menu.SEPARATOR
        yield from map(app_item, app.updates.missing())

    def switch(text: str, name: str):
        return pystray.MenuItem(text, lambda i, it: app.call(lambda: app.flip(name)), checked=lambda it: app.on(name))

    menu = pystray.Menu(
        pystray.MenuItem("펫 보이기", lambda i, it: app.call(lambda: app.set_shown(not app.shown())),
                         checked=lambda it: app.shown(), default=True),
        pystray.MenuItem("캐릭터", pystray.Menu(pet_items)),
        pystray.MenuItem("색", pystray.Menu(lambda: map(colour_item, app.colours()))),
        pystray.MenuItem("옷", pystray.Menu(*map(outfit_item, (BY_MONTH, BARE, *art.OUTFITS))),
                         visible=lambda it: art.CLOTHES.is_dir()),       # it can be installed without them
        pystray.MenuItem("모양", pystray.Menu(style_item("부드럽게", "smooth"), style_item("도트", "dots"))),
        pystray.MenuItem("크기", pystray.Menu(*map(size_item, pet.GROWN))),
        pystray.MenuItem("펫 속도", pace_menu("pet_pace")),
        pystray.MenuItem("글자 흐르는 속도", pace_menu("text_pace")),
        pystray.MenuItem("재주 부리기", lambda i, it: app.call(app.do_trick), enabled=lambda it: app.shown()),
        pystray.MenuItem("제자리에 두기", lambda i, it: app.call(lambda: app.set_staying(app.stays_at() is None)),
                         checked=lambda it: app.stays_at() is not None, enabled=lambda it: app.shown()),
        pystray.MenuItem("재우기", lambda i, it: app.call(lambda: app.set_sleeping(not app.sleeping)),
                         checked=lambda it: app.sleeping, enabled=lambda it: app.shown()),
        pystray.Menu.SEPARATOR,
        switch("사용량 알림", "usage"),
        switch("정각 알림", "chime"),
        switch("Claude 답변 보여 주기", "answers"),
        switch("새 버전 알림", "updates"),
        switch("Teams 이모티콘 버튼", "teams"),
        pystray.MenuItem("Windows 시작 시 자동 실행", lambda i, it: autostart.set(not autostart.get()),
                         checked=lambda it: autostart.get()),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem("함께 쓰면 좋은 앱", pystray.Menu(app_items), visible=lambda it: bool(app.updates.missing())),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem("종료", lambda i, it: app.call(app.quit)),
    )
    icon = tray_icon(app, "peddy", tray_image(app), APP_NAME, menu)

    def update() -> None:
        icon.icon = tray_image(app)
        icon.update_menu()

    def ready(i) -> None:
        i.visible = True
        app.update_tray, app.notify = update, i.notify

    icon.run_detached(ready)
    return icon


# ---- start -------------------------------------------------------------------------------------

_show_event = None  # set by a second start to bring a hidden pet back
_quit_event = None  # set by the installer


def single_instance() -> bool:
    global _show_event, _quit_event
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.CreateEventW.restype = wintypes.HANDLE
    k.CreateEventW.argtypes = [wintypes.LPVOID, wintypes.BOOL, wintypes.BOOL, wintypes.LPCWSTR]
    _show_event = k.CreateEventW(None, False, False, "Local\\peddy-show")
    k.CreateMutexW(None, False, "Local\\peddy")
    first = ctypes.get_last_error() != 183  # ERROR_ALREADY_EXISTS
    if first:
        _quit_event = k.CreateEventW(None, False, False, "Local\\peddy-quit")
    return first


def quit_asked() -> bool:
    """By packaging/install.ps1, which is about to replace this Peddy."""
    return bool(_quit_event) and ctypes.windll.kernel32.WaitForSingleObject(wintypes.HANDLE(_quit_event), 0) == 0


def ask_to_show() -> None:
    if _show_event:
        ctypes.windll.kernel32.SetEvent(wintypes.HANDLE(_show_event))


def show_asked() -> bool:
    return bool(_show_event) and ctypes.windll.kernel32.WaitForSingleObject(wintypes.HANDLE(_show_event), 0) == 0


def main() -> int:
    by_windows = autostart.FLAG in sys.argv
    store.HOME.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(filename=str(store.LOG), level=logging.INFO,
                        format="%(asctime)s %(levelname)s %(message)s", encoding="utf-8")
    if not single_instance():
        log.info("already running; this copy exits")
        if not by_windows:
            ask_to_show()
        return 0
    # an uncaught error anywhere ends up in the log, so that a closed pet tells why
    sys.excepthook = lambda t, e, tb: log.critical("uncaught error", exc_info=(t, e, tb))
    threading.excepthook = lambda a: log.critical("uncaught error in %s", a.thread.name if a.thread else "?",
                                                  exc_info=(a.exc_type, a.exc_value, a.exc_traceback))
    log.info("started (pid %s)", os.getpid())
    app = App()
    app.root.report_callback_exception = lambda t, e, tb: log.error("error in a Tk callback", exc_info=(t, e, tb))
    if not by_windows and not app.shown():  # you started it, so let it be seen
        app.set_shown(True)
    icon = run_tray(app)
    try:
        app.root.mainloop()
    finally:
        icon.stop()
        log.info("stopped")
    return 0


if __name__ == "__main__":
    sys.exit(main())
