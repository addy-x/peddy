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
from datetime import datetime

from . import art, autostart, figure, pet, sources, store, theme
from .bubble import Line
from .sources.clock import hour_name

APP_NAME = "Peddy"
READ_MS = 3000   # how often the sources and the picture folder are read
POLL_MS = 100    # how often clicks in the tray menu are picked up
SHIFT_MS = 6000  # the colour that changes by itself: how often, and by how many degrees
SHIFT = 12
PLAIN, SHIFTING = "원래 색", "저절로 바뀌기"
COLOURS = (PLAIN, *figure.COLOURS, SHIFTING)

log = logging.getLogger("peddy")

# in the tray menu -> times the usual speed
PACES = {"아주 느리게": 0.5, "느리게": 0.7, "보통": 1, "빠르게": 1.5, "아주 빠르게": 2}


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
        # Segoe UI has no Hangul, so Korean fell back to another face; use one that has both
        fams = set(tkfont.families(self.root))
        pick = lambda *names: next((n for n in names if n in fams), "")
        face = pick("Pretendard", "Pretendard Variable", "맑은 고딕") or "Malgun Gothic"
        bold = pick("Pretendard SemiBold", "Pretendard Variable SemiBold")
        self.font_b = (bold, self.px(9)) if bold else (face, self.px(9), "bold")
        self.font_s = (face, self.px(8))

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
            self.tell()
            found = art.catalog()
            if found != self.pets:
                self.pets = found
                self.apply_pet()
                self.changed()
            if self.pet and self.pet.bubble:
                self.pet.bubble.paint()
        except Exception:  # noqa: BLE001
            log.exception("tick")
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

    def told(self) -> list[sources.Item]:
        """What the bubble shows after a click."""
        return self.items + ([self.answer] if self.answer and self.on("answers") else [])

    def poll(self) -> None:
        try:
            if show_asked():
                self.set_shown(True)
            while not self.jobs.empty():
                self.jobs.get()()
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
        return name if name in self.pets else art.DEFAULT

    def on(self, name: str) -> bool:
        """'usage' (when a quota changes), 'chime' (on the hour) and 'answers' (of Claude); all are on until you turn them off."""
        return self.settings.get(name, True) is not False

    def flip(self, name: str) -> None:
        self.settings[name] = not self.on(name)
        self.save()

    def colour(self) -> str:
        name = self.settings.get("colour")
        return name if name in COLOURS else PLAIN

    def hue(self) -> float | None:
        return self.shift if self.colour() == SHIFTING else figure.COLOURS.get(self.colour())

    def dots(self) -> bool:
        return self.settings.get("style") == "dots"

    def pace(self, what: str) -> float:
        """How many times the usual speed: 'pet_pace' of the pet, 'text_pace' of a long line in its card."""
        return PACES.get(self.settings.get(what), 1)

    def pick_pace(self, what: str, name: str) -> None:
        self.settings[what] = name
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
        hue = self.shift

        def prepare() -> None:
            made = shown.figure_in(hue)
            self.call(lambda: self.pet is shown and self.colour() == SHIFTING and shown.dress(made))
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

    def quit(self) -> None:
        if self.pet:
            self.pet.close()
        self.root.destroy()


# ---- tray --------------------------------------------------------------------------------------

def tray_image(app: App):
    """The picked pet in its colour, or the default one if its picture cannot be opened."""
    try:
        hue = None if app.colour() == SHIFTING else app.hue()
        return figure.recolour(art.icon(app.pets[app.pet_name()], 64), hue)
    except (OSError, ValueError, KeyError):
        return art.icon(art.catalog((art.BUILT_IN,))[art.DEFAULT], 64)


def run_tray(app: App):
    import pystray

    def pet_item(name: str):
        return pystray.MenuItem(name, lambda i, it: app.call(lambda: app.pick_pet(name)),
                                checked=lambda it: app.pet_name() == name, radio=True)

    def pet_items():  # asked again at every update of the menu, so new pictures show up
        yield from map(pet_item, list(app.pets))
        yield pystray.Menu.SEPARATOR
        yield pystray.MenuItem("캐릭터 그림 폴더 열기…", lambda i, it: app.call(app.open_folder))

    def colour_item(name: str):
        return pystray.MenuItem(name, lambda i, it: app.call(lambda: app.pick_colour(name)),
                                checked=lambda it: app.colour() == name, radio=True)

    def style_item(text: str, name: str):
        return pystray.MenuItem(text, lambda i, it: app.call(lambda: app.pick_style(name)),
                                checked=lambda it: app.dots() == (name == "dots"), radio=True)

    def pace_menu(what: str) -> pystray.Menu:
        def item(name: str):
            return pystray.MenuItem(name, lambda i, it: app.call(lambda: app.pick_pace(what, name)),
                                    checked=lambda it: app.pace(what) == PACES[name], radio=True)
        return pystray.Menu(*map(item, PACES))

    def switch(text: str, name: str):
        return pystray.MenuItem(text, lambda i, it: app.call(lambda: app.flip(name)), checked=lambda it: app.on(name))

    menu = pystray.Menu(
        pystray.MenuItem("펫 보이기", lambda i, it: app.call(lambda: app.set_shown(not app.shown())),
                         checked=lambda it: app.shown(), default=True),
        pystray.MenuItem("캐릭터", pystray.Menu(pet_items)),
        pystray.MenuItem("색", pystray.Menu(*map(colour_item, COLOURS))),
        pystray.MenuItem("모양", pystray.Menu(style_item("부드럽게", "smooth"), style_item("도트", "dots"))),
        pystray.MenuItem("펫 속도", pace_menu("pet_pace")),
        pystray.MenuItem("글자 흐르는 속도", pace_menu("text_pace")),
        pystray.MenuItem("재주 부리기", lambda i, it: app.call(app.do_trick), enabled=lambda it: app.shown()),
        pystray.MenuItem("재우기", lambda i, it: app.call(lambda: app.set_sleeping(not app.sleeping)),
                         checked=lambda it: app.sleeping, enabled=lambda it: app.shown()),
        pystray.Menu.SEPARATOR,
        switch("사용량 알림", "usage"),
        switch("정각 알림", "chime"),
        switch("Claude 답변 보여 주기", "answers"),
        pystray.MenuItem("Windows 시작 시 자동 실행", lambda i, it: autostart.set(not autostart.get()),
                         checked=lambda it: autostart.get()),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem("종료", lambda i, it: app.call(app.quit)),
    )
    icon = pystray.Icon("peddy", tray_image(app), APP_NAME, menu)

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


def single_instance() -> bool:
    global _show_event
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.CreateEventW.restype = wintypes.HANDLE
    k.CreateEventW.argtypes = [wintypes.LPVOID, wintypes.BOOL, wintypes.BOOL, wintypes.LPCWSTR]
    _show_event = k.CreateEventW(None, False, False, "Local\\peddy-show")
    k.CreateMutexW(None, False, "Local\\peddy")
    return ctypes.get_last_error() != 183  # ERROR_ALREADY_EXISTS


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
