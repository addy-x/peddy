"""New versions of the apps that go with Peddy, and of Peddy itself.

Every half a minute it looks which of them are installed (the registry, no network), and once a day it asks GitHub for the
number of the newest release of those. Only the name of the repository is sent. Both happen in another thread, so that
neither a slow disk nor a missing network stops the pet; what they found is handed to the window's thread.

~/.peddy/updates.json keeps the answers of the day, which versions you put off with "다음에", and which version of Peddy ran last.

To add an app: a line in APPS, a picture in peddy/apps, and its way in `Finder` if it has no entry among the installed apps.
"""
from __future__ import annotations

import functools
import json
import logging
import os
import re
import sys
import threading
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from PIL import Image

from . import __version__, art, ring, store, theme, whatsnew
from .bubble import Line

log = logging.getLogger("peddy")

OWNER = "addy-x"
API = f"https://api.github.com/repos/{OWNER}"
SCAN_S = 30                         # how often it looks what is installed
FIRST_S = 15                        # after the start, when the network may not be there yet
RETRY_S = (60, 300, 1800, 7200, 21600)      # after one, two, ... rounds in a row without an answer
TIMEOUT_S = 10
MOST = 2_000_000                    # bytes of an answer
KEEP_S = 12 * 3600                  # so long the news waits until you are at the computer
WIDEST = 32                         # letters in a line of versions
UNINSTALL = r"Software\Microsoft\Windows\CurrentVersion\Uninstall"
PICTURES = Path(__file__).parent / "apps"
RUN = r"Software\Microsoft\Windows\CurrentVersion\Run"


@dataclass(frozen=True)
class App:
    name: str
    repo: str
    about: str          # one line in the tray menu
    exe: str
    run: str            # its name among the Run entries, which start with Windows
    picture: str = ""   # in peddy/apps; without one it is drawn (see `icon`)
    setup: str = ""     # the installer in its releases, as <setup>.zip with <setup>.exe in it; "" if it has none
    mutex: str = ""     # there while the app runs
    options: tuple[str, ...] = ()       # to start it again just as it was
    closing: str = ""   # if its installer asks it to end by itself: what is said meanwhile, and what to look at if it did not
    still_on: str = ""
    fragile: bool = False               # its installer does not put the old version back when it fails

    @property
    def page(self) -> str:
        """Where to get it. Written here and not taken from an answer, so nothing else can be opened."""
        return f"https://github.com/{OWNER}/{self.repo}/releases/latest"

    @functools.lru_cache(maxsize=32)        # an open bubble is painted again every few seconds
    def icon(self, size: int, dark: bool) -> Image.Image:
        if self is PEDDY:
            return art.icon(art.catalog((art.BUILT_IN,))[art.DEFAULT], size)
        if not self.picture:    # AI Battery's own is a ring too
            return ring.ring(size, size * 0.17, 0.75, "#0a84ff" if dark else "#0a7cf0", (142, 142, 147, 110), (0, 0, 0, 0))
        with Image.open(PICTURES / self.picture) as img:
            return img.convert("RGBA").resize((size, size), Image.LANCZOS)


PEDDY = App("Peddy", "peddy", "", "Peddy.exe", "Peddy", setup="Peddy-Setup")
APPS = (PEDDY,
        App("AI Battery", "ai-battery", "남은 AI 사용량이 말풍선에 나와요", "AI Battery.exe", "AI Battery",
            setup="AI-Battery-Setup", mutex=r"Local\ai-battery-widget", options=("--autostart",), fragile=True),
        App("Memos", "Memos", "화면에 띄워 두고 쓰는 스티커 메모", "Memos.exe", "MemoitApp", "memos.png",
            setup="Memos-Setup", mutex=r"Local\MemoitApp_SingleInstance",
            closing="저장하고 잠깐 닫아요", still_on="저장하지 못한 글이나 설정이 있는지 봐 주세요"),
        App("Hotzone Converter", "hotzone-converter", "끌어 놓으면 파일 형식을 바꿔요", "HotzoneConverter.exe",
            "HotzoneConverter", "hotzone.png", setup="Hotzone-Converter-Setup", mutex=r"Local\HotzoneConverter_SingleInstance",
            closing="변환이 끝나면 잠깐 닫아요", still_on="변환이 끝났는지 봐 주세요"))


@dataclass(frozen=True)
class Notice:
    app: App
    new: str
    old: str
    can: bool = False       # Peddy can replace it by itself

    @property
    def title(self) -> str:
        return f"{self.app.name} {ending(self.new, '이', '가')} 나왔어요"

    @property
    def going(self) -> str:
        return f"{self.app.name} {self.new}{'으로' if self.new[-1:] in '036' else '로'} 업데이트"

    @property
    def now(self) -> str:
        return f"지금 쓰는 버전은 {ending(self.old, '이에요', '예요')}"


# ---- numbers and words -------------------------------------------------------------------------

def number(text) -> tuple[int, ...] | None:
    """'v4.2.0' -> (4, 2); None for anything else, also for a trial version like 1.0-beta. Zeros at the end do not count."""
    found = re.fullmatch(r"\s*[vV]?(\d{1,5}(?:\.\d{1,5}){0,3})\s*", text, re.ASCII) if isinstance(text, str) else None
    if not found:
        return None
    parts = [int(n) for n in found[1].split(".")]
    while parts and not parts[-1]:
        parts.pop()
    return tuple(parts)


def tidy(text: str) -> str:
    """'v4.2.0' -> '4.2.0', and Windows' '0.3.0.0' -> '0.3.0'."""
    return re.sub(r"^(\d+\.\d+\.\d+)\.0$", r"\1", text.strip().lstrip("vV"))


def newer(a, b) -> bool:
    a, b = number(a), number(b)
    return a is not None and b is not None and a > b


def ending(text: str, closed: str, open_: str) -> str:
    """The number with the ending that fits how its last digit is read: 4.2.0이, 4.2.1이, 4.2.2가."""
    return text + (open_ if text[-1:] in "2459" else closed)


def news(notices: list[Notice]) -> Line:
    """What the pet says by itself."""
    press = f"저를 누르면 {'업데이트' if any(n.can for n in notices) else '다운로드'}할 수 있어요"
    if len(notices) == 1:
        return Line(f"{notices[0].app.name} 새 버전이 나왔어요", press, theme.NEW)
    lines = [""]
    for n in notices:
        one = f"{n.app.name} {n.new}"
        if lines[-1] and len(lines[-1]) + 3 + len(one) > WIDEST:
            lines.append("")
        lines[-1] += f" · {one}" if lines[-1] else one
    return Line(f"새 버전이 {len(notices)}개 나왔어요", "\n".join((*lines, press)), theme.NEW)


def hello(version: str, blue: tuple[str, str]) -> Line:
    """What the pet says when it is back as a newer version."""
    told = whatsnew.lines(version)
    return Line(f"Peddy {version}{'으로' if version[-1:] in '036' else '로'} 업데이트했어요", "\n".join(told), blue, PEDDY.page) if told \
        else Line("Peddy를 업데이트했어요", f"이제 {ending(version, '이에요', '예요')}", blue)


# ---- what is installed -------------------------------------------------------------------------

def _values(key: str) -> dict:
    """The values of a key of this user; {} if it is not there."""
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key) as k:
            return {name: value for name, value, _ in (winreg.EnumValue(k, n) for n in range(winreg.QueryInfoKey(k)[1]))}
    except OSError:
        return {}


def program(command) -> Path | None:
    """The .exe that a Run entry starts, which may have quotes around it and options after it."""
    found = re.match(r'\s*(?:"([^"]+)"|(.+?\.exe)(?=\s|$))', command, re.I) if isinstance(command, str) else None
    return Path(found[1] or found[2]) if found else None


class Finder:
    """Peddy, AI Battery and Memos are installed by install.ps1, which enters them among the installed apps with their
    version, and so does the installer of Hotzone Converter. Up to 0.3.0 that was only unpacked, anywhere: it enters itself
    among the Run entries, and if you switched that off its log still says where it was. A Memos from before 4.0.0 was a single file, also found by its Run entry."""

    def __init__(self, values=None, version_of=None, local: Path | None = None, here: Path | None = None) -> None:
        from . import win
        # where the running Peddy is, unless it is started from its source
        self.here = here or (Path(sys.executable).parent if getattr(sys, "frozen", False) else None)
        self.values = values or _values
        self.version_of = version_of or win.file_version
        self.local = local or Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local")

    def __call__(self) -> dict[str, str]:
        """name -> version of those that are installed; "" if its version cannot be told."""
        found = {PEDDY.name: __version__}
        for app in APPS[1:]:
            version = self.version(app)
            if version is not None:
                found[app.name] = version
        return found

    def folder(self, app: App) -> Path | None:
        """Where its installer has put it. For Peddy only if that is the one that runs."""
        folder = self.values(rf"{UNINSTALL}\{app.name}").get("InstallLocation")
        if isinstance(folder, str) and folder and (Path(folder) / app.exe).is_file():   # an entry can outlive its app
            return Path(folder) if app is not PEDDY or Path(folder) == self.here else None
        return None

    def version(self, app: App) -> str | None:
        if folder := self.folder(app):
            said = self.values(rf"{UNINSTALL}\{app.name}").get("DisplayVersion")
            return tidy(said) if number(said) else self.version_of(folder / app.exe)
        for exe in self.places(app):
            if exe and exe.name.lower() == app.exe.lower() and exe.is_file():
                return self.version_of(exe)
        return None

    def places(self, app: App):
        yield program(self.values(RUN).get(app.run))
        if app.repo == "hotzone-converter":
            yield self.logged()
            yield Path(r"C:\Tools\HotzoneConverter") / app.exe      # where its README suggested to put it

    def logged(self) -> Path | None:
        """An unpacked Hotzone Converter writes down where it is when it enters itself among the Run entries."""
        try:
            text = (self.local / "HotzoneConverter" / "hotzone.log").read_text("utf-8", errors="replace")
        except OSError:
            return None
        found = re.findall(r'시작 프로그램 등록: ("[^"\n]+")', text)
        return program(found[-1]) if found else None


# ---- what GitHub has ---------------------------------------------------------------------------

def newest(app: App) -> dict:
    """What GitHub says about the newest release, {} if there is none. OSError or ValueError without an answer. Trial versions
    and drafts are not among those that GitHub gives as the latest."""
    request = urllib.request.Request(f"{API}/{app.repo}/releases/latest",
                                     headers={"Accept": "application/vnd.github+json", "User-Agent": "Peddy"})
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_S) as answer:
            data = json.loads(answer.read(MOST))
    except urllib.error.HTTPError as e:
        if e.code == 404:       # the app has no release
            return {}
        raise
    if not isinstance(data, dict) or "tag_name" not in data:    # e.g. the sign-in page of a hotel
        raise ValueError("not a release")
    return data


def ask(app: App) -> str:
    """The number of the newest release, '' if there is none or it has no plain number."""
    tag = newest(app).get("tag_name")
    return tidy(tag) if number(tag) else ""


# ---- all of it ---------------------------------------------------------------------------------

class Updates:
    """`call` runs a function on the window's thread, where everything but `_round` happens."""

    def __init__(self, call, changed=lambda: None, path: Path | None = None, find=None, ask=ask, clock=time.monotonic) -> None:
        self.call, self.changed, self.path = call, changed, path or store.HOME / "updates.json"
        self.find, self.ask, self.clock = find or Finder(), ask, clock
        saved = store.read_json(self.path)
        pairs = lambda name: {k: v for k, v in (saved.get(name) if isinstance(saved.get(name), dict) else {}).items()
                              if isinstance(v, str)}
        self.latest, self.asked, self.put_off = pairs("latest"), pairs("asked"), pairs("put_off")
        self.installed: dict[str, str] | None = None    # None: not looked yet
        self.can: set[str] = set()                      # those that an installer has put where they are
        self.was_updating = pairs("updating")           # before this start: {"version", "at"}, or {}
        self.now_updating: dict[str, str] = {}
        # which Peddy ran before this one: None if none did, "" for one up to 0.13.0, which did not write it down
        ran = saved.get("ran")
        self.ran = ran if isinstance(ran, str) else "" if saved or (self.path.parent / store.SETTINGS.name).exists() else None
        self.writing = threading.Lock()                 # `updating` is also called by the installer's thread
        self.replacing = lambda: ""     # set by the app: which one is being replaced right now
        self.busy, self.scan_at, self.ask_at, self.failed = False, 0.0, clock() + FIRST_S, 0
        self.said: set[tuple[str, str]] = set()         # since the start
        self.untold = False                             # an answer has come that the pet has not told yet

    # ---- what the bubble and the menu show

    def notices(self) -> list[Notice]:
        """The installed apps with a newer version that you have not put off."""
        found = []
        for app in APPS:
            old, new = (self.installed or {}).get(app.name), self.latest.get(app.name)
            if old and newer(new, old) and (app.name not in self.put_off or newer(new, self.put_off[app.name])):
                found.append(Notice(app, new, old, bool(app.setup) and app.name in self.can))
        return found

    def missing(self) -> list[App]:
        """The apps to suggest. None before the first look, so that the menu does not suggest one you have."""
        return [] if self.installed is None else [app for app in APPS if app.name not in self.installed]

    def later(self, but: tuple[str, ...] = ()) -> None:
        """'다음에': no more about these versions, but about newer ones."""
        self.put_off.update({n.app.name: n.new for n in self.notices() if n.app.name not in but})
        self.save()

    def to_say(self) -> Line | None:
        """After an answer: what is new since the start of Peddy, together with what else there is. So it is said once after
        the computer starts, and while Peddy stays on only when there is more."""
        if not self.untold:
            return None
        self.untold = False
        notices = self.notices()
        fresh = {(n.app.name, n.new) for n in notices} - self.said
        self.said |= fresh
        return news(notices) if fresh else None

    def installed_now(self, name: str, version: str) -> None:
        """An update has just been done: do not wait for the next look."""
        self.installed = {**(self.installed or {}), name: version}
        self.scan_at = 0.0
        self.changed()

    def updating(self, version: str) -> None:
        """Peddy is about to be replaced by this version, so that the next one knows whether that worked."""
        self.now_updating = {"version": version, "at": str(int(time.time()))} if version else {}
        self._write()

    def outcome(self) -> tuple[str, bool, bool] | None:
        """Once after the start, if Peddy was being replaced before it: the version, whether it is there, and whether that was
        just now."""
        was, self.was_updating = self.was_updating, {}
        if number(was.get("version")) is None:
            return None
        self.save()
        at = was.get("at", "")
        return was["version"], not newer(was["version"], __version__), at.isdecimal() and 0 <= time.time() - int(at) < 600

    def installed_by_hand(self) -> bool:
        """Once after the start, if a newer Peddy was put over an older one without "업데이트"."""
        ran, self.ran = self.ran, __version__
        if ran != __version__:
            self.save()
        return ran is not None and (not ran or newer(__version__, ran))

    # ---- the rounds

    def tick(self, on: bool) -> None:
        """Every few seconds. Without `on` it only looks what is installed, and nothing goes out."""
        now = self.clock()
        if self.busy or now < self.scan_at:
            return
        self.busy, self.scan_at = True, now + SCAN_S
        today = f"{date.today():%Y-%m-%d}"
        asked = {name for name, day in self.asked.items() if day == today} if on and now >= self.ask_at else None
        threading.Thread(target=self._round, args=(asked, today), name="updates", daemon=True).start()

    def _round(self, asked: set[str] | None, today: str) -> None:
        """In its own thread. It asks for the installed apps that have not had an answer today."""
        installed, answers, failed, can = None, {}, [], set()
        try:
            installed = self.find()
            if folder := getattr(self.find, "folder", None):
                can = {app.name for app in APPS if folder(app)}
            for app in APPS if asked is not None else ():
                if installed.get(app.name) and app.name not in asked:
                    try:
                        answers[app.name] = self.ask(app)
                    except Exception as e:  # noqa: BLE001 - no network, a proxy, any kind of answer: it is asked again later
                        failed.append(f"{app.name}: {type(e).__name__}")
        except Exception:  # noqa: BLE001 - the next round still comes
            log.exception("updates")
        self.call(lambda: self._done(installed, answers, failed, today, can))

    def _done(self, installed: dict[str, str] | None, answers: dict[str, str], failed: list[str], today: str,
              can: set[str]) -> None:
        self.busy = False
        before = self.installed, self.notices()
        if installed is not None:
            busy = self.replacing()     # its files are away for a moment
            kept = {busy: self.installed[busy]} if busy and busy in (self.installed or {}) else {}
            self.installed, self.can = {**installed, **kept}, can | {busy} & self.can
        if failed:
            self.failed += 1
            wait = RETRY_S[min(self.failed, len(RETRY_S)) - 1]
            self.ask_at = self.clock() + wait
            log.info("no answer about new versions (%s); again in %s min", ", ".join(failed), wait // 60)
        elif answers:
            self.failed = 0
        if answers:
            self.latest.update(answers)
            self.asked.update(dict.fromkeys(answers, today))
            self.untold = True
            self.save()
            log.info("newest versions: %s", ", ".join(f"{k} {v or '-'}" for k, v in answers.items()))
        if (self.installed, self.notices()) != before:
            self.changed()

    def save(self) -> None:
        try:
            self._write()
        except OSError:
            log.exception("updates.json")

    def _write(self) -> None:
        with self.writing:
            store.write_json(self.path, {"latest": self.latest, "asked": self.asked, "put_off": self.put_off,
                                         "updating": self.now_updating, "ran": self.ran if self.ran is not None else ""})
