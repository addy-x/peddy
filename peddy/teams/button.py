"""Teams 입력칸의 서식(A연필) 버튼 왼쪽에 뜨는 작은 버튼과 이모티콘 메뉴. 누른 이모티콘을 입력칸에 넣는다. 보내지는 않는다.

Peddy가 켜는 작은 프로그램이다(teams/__init__.py). 그래서 여기서 무엇이 잘못되어도 펫은 그대로 돈다.
Peddy가 끝나거나, 메뉴에서 끄거나, Teams가 없어지면 스스로 끝난다.

Teams에서는 서식·이모지 버튼의 네모(위치)만 읽는다. 대화 글은 읽지 않는다.
기억할 것은 ~/.peddy/teams.json에, 오류는 ~/.peddy/teams.log에 적는다. Peddy의 설정은 읽기만 한다.

시험할 때: python -m peddy --teams [--corner] [--log 파일] [--seconds N] [--pin 창번호]
--pin은 그 창을 앞에 있는 창으로 친다(Teams를 앞으로 가져오지 않고 시험할 때).
--corner는 버튼을 못 읽는 것처럼 창 오른쪽 아래를 기준으로 잡는다.
"""
from __future__ import annotations

import argparse
import ctypes
import json
import os
import threading
import time
import tkinter as tk
import traceback
from ctypes import wintypes as w
from pathlib import Path

from PIL import Image

from .. import art, store, win
from . import CLASS, paste
from .book import Book, carry_over
from .menu import EDGE, H as TALL, W as WIDE, Menu, button

KEEP, ERRORS = store.HOME / "teams.json", store.HOME / "teams.log"
TRIAL = Path.home() / ".peddy-teams-test.json"      # 시험판이 쓰던 설정
PICTURES = Path(__file__).parent.parent / "emoticons"
GONE_S = 30     # Teams의 창이 이만큼 없으면 끝낸다. 다시 켜지면 Peddy가 또 켠다
# 찾을 버튼의 이름. 한 줄에서 맨 왼쪽 것이 기준이다. 한국어 Teams만 봤고, "숨기기"는 짐작이다
NAMES = ("이모지, GIF, 스티커.", "서식 옵션 표시", "서식 옵션 숨기기")

u = ctypes.WinDLL("user32")
k = ctypes.WinDLL("kernel32")
u.GetForegroundWindow.restype = u.FindWindowW.restype = w.HWND
k.OpenProcess.restype = w.HANDLE
u.MonitorFromWindow.restype = w.HANDLE
u.GetDC.restype = w.HDC
u.GetWindow.restype = u.WindowFromPoint.restype = u.GetAncestor.restype = w.HWND
u.SetWindowPos.argtypes = [w.HWND, w.HWND] + [ctypes.c_int] * 4 + [w.UINT]
H = w.HWND


def window_rect(hwnd: int) -> tuple[int, int, int, int]:
    r = w.RECT()
    u.GetWindowRect(H(hwnd), ctypes.byref(r))
    return r.left, r.top, r.right, r.bottom


_teams: dict[int, bool] = {}


def is_teams(hwnd: int | None) -> bool:
    if not hwnd:
        return False
    if hwnd not in _teams:
        name = ctypes.create_unicode_buffer(64)
        u.GetClassNameW(H(hwnd), name, 64)
        pid, path, n = w.DWORD(), ctypes.create_unicode_buffer(600), w.DWORD(600)
        u.GetWindowThreadProcessId(H(hwnd), ctypes.byref(pid))
        proc = k.OpenProcess(0x1000, False, pid.value)
        k.QueryFullProcessImageNameW(w.HANDLE(proc), 0, path, ctypes.byref(n))
        k.CloseHandle(w.HANDLE(proc))
        _teams[hwnd] = name.value == CLASS and path.value.lower().endswith("\\ms-teams.exe")
    return _teams[hwnd]


_noted: dict[str, float] = {}


def note_error() -> None:
    """방금 난 오류가 코드의 어디서 났는지 적는다. 같은 것은 1분에 한 번만. 화면이나 대화의 글은 넣지 않는다."""
    text = traceback.format_exc()
    now = time.monotonic()
    if now - _noted.get(text, -99) < 60:
        return
    _noted[text] = now
    try:
        if ERRORS.exists() and ERRORS.stat().st_size > 200_000:
            ERRORS.replace(ERRORS.with_suffix(".old.log"))
        with ERRORS.open("a", encoding="utf-8") as f:
            f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')}\n{text}\n")
    except OSError:
        pass


# ---- UI Automation을 설치 없이 ctypes로 ----

class GUID(ctypes.Structure):
    _fields_ = [("a", w.DWORD), ("b", w.WORD), ("c", w.WORD), ("d", ctypes.c_ubyte * 8)]

    @classmethod
    def of(cls, text: str) -> "GUID":
        g = cls()
        ctypes.oledll.ole32.CLSIDFromString(text, ctypes.byref(g))
        return g


class VARIANT(ctypes.Structure):
    _fields_ = [("vt", w.WORD), ("r", w.WORD * 3), ("val", ctypes.c_void_p), ("pad", ctypes.c_void_p)]


P, OUT = ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p)


def call(obj: int, slot: int, types: tuple, *args) -> None:
    """COM 객체의 slot번째 함수. 실패하면 OSError."""
    table = ctypes.cast(ctypes.cast(obj, ctypes.POINTER(P))[0], ctypes.POINTER(P))
    ctypes.WINFUNCTYPE(ctypes.HRESULT, P, *types)(table[slot])(obj, *args)


def release(obj: int | None) -> None:
    if obj:
        table = ctypes.cast(ctypes.cast(obj, ctypes.POINTER(P))[0], ctypes.POINTER(P))
        ctypes.WINFUNCTYPE(w.ULONG, P)(table[2])(obj)


class Uia:
    BUTTON, EDIT, DOCUMENT = 50000, 50004, 50030

    def __init__(self) -> None:
        ctypes.oledll.ole32.CoInitializeEx(None, 0)
        self.a = P()
        ctypes.oledll.ole32.CoCreateInstance(
            ctypes.byref(GUID.of("{ff48dba4-60ef-4201-aa87-54103eef594e}")), None, 1,
            ctypes.byref(GUID.of("{30cbe57d-d9d0-452a-ab13-7ac5ac4825ee}")), ctypes.byref(self.a))
        names = self._is(30005, NAMES[0])
        for other in NAMES[1:]:
            names = self._join(28, names, self._is(30005, other))
        self.icons = self._join(25, self._is(30003, self.BUTTON), names)
        self.edit = self._is(30003, self.EDIT)
        self.document = self._is(30003, self.DOCUMENT)

    def _is(self, prop: int, value: int | str) -> int:
        v, out = VARIANT(), P()
        if isinstance(value, str):
            ctypes.windll.oleaut32.SysAllocString.restype = P
            v.vt, v.val = 8, ctypes.windll.oleaut32.SysAllocString(ctypes.c_wchar_p(value))
        else:
            v.vt, v.val = 3, value
        call(self.a.value, 23, (ctypes.c_int, VARIANT, OUT), prop, v, ctypes.byref(out))
        return out.value

    def _join(self, slot: int, one: int, two: int) -> int:
        """25는 둘 다, 28은 둘 중 하나."""
        out = P()
        call(self.a.value, slot, (P, P, OUT), one, two, ctypes.byref(out))
        return out.value

    def _all(self, hwnd: int, condition: int) -> list[int]:
        root, arr, n, found = P(), P(), ctypes.c_int(), []
        call(self.a.value, 6, (H, OUT), hwnd, ctypes.byref(root))
        try:
            call(root.value, 6, (ctypes.c_int, P, OUT), 4, condition, ctypes.byref(arr))
            if arr.value:
                call(arr.value, 3, (ctypes.POINTER(ctypes.c_int),), ctypes.byref(n))
                for i in range(n.value):
                    e = P()
                    call(arr.value, 4, (ctypes.c_int, OUT), i, ctypes.byref(e))
                    found.append(e.value)
        finally:
            release(arr.value)
            release(root.value)
        return found

    def rect(self, e: int) -> tuple[int, int, int, int] | None:
        """지금 보이는 자리. 안 보이면 None."""
        r, off = w.RECT(), w.BOOL()
        call(e, 43, (ctypes.POINTER(w.RECT),), ctypes.byref(r))
        call(e, 38, (ctypes.POINTER(w.BOOL),), ctypes.byref(off))
        return None if off.value or r.right <= r.left or r.bottom <= r.top else (r.left, r.top, r.right, r.bottom)

    def _focus_y(self) -> int | None:
        e = P()
        try:
            call(self.a.value, 8, (OUT,), ctypes.byref(e))
            r = self.rect(e.value) if e.value else None
            return (r[1] + r[3]) // 2 if r else None
        except OSError:
            return None
        finally:
            release(e.value)

    def _in(self, near: tuple) -> bool:
        """커서가 이 줄의 입력칸에 있는지."""
        e, kind = P(), ctypes.c_int()
        try:
            call(self.a.value, 8, (OUT,), ctypes.byref(e))
            if not e.value:
                return False
            call(e.value, 21, (ctypes.POINTER(ctypes.c_int),), ctypes.byref(kind))
            r = self.rect(e.value)
            return kind.value == self.EDIT and bool(r) and self._gap(r, near) < near[3] - near[1]
        except OSError:
            return False
        finally:
            release(e.value)

    @staticmethod
    def _gap(box: tuple, near: tuple) -> int:
        return max(0, near[1] - box[3], box[1] - near[3]) + max(0, box[0] - near[0])

    def to_box(self, hwnd: int, near: tuple) -> bool:
        """기준 버튼 옆 입력칸에 커서를 둔다. 확인되지 않으면 False."""
        if self._in(near):
            return True
        boxes = [(r, e) for e in self._all(hwnd, self.edit) if (r := self.rect(e)) or release(e)]
        try:
            if not boxes:
                return False
            r, e = min(boxes, key=lambda b: self._gap(b[0], near))
            if self._gap(r, near) >= near[3] - near[1]:
                return False
            call(e, 3, ())
        finally:
            for _, one in boxes:
                release(one)
        for _ in range(10):
            time.sleep(0.03)
            if self._in(near):
                return True
        return False

    def find(self, hwnd: int) -> tuple[int | None, int, bool]:
        """(기준 버튼, 입력칸 수, 화면을 읽을 수는 있었는지). 입력칸이 여럿이면 글 쓰는 칸에 가까운 것."""
        seen = []
        for e in self._all(hwnd, self.icons):
            r = self.rect(e)
            if r:
                seen.append((r, e))
            else:
                release(e)
        if not seen:
            docs = self._all(hwnd, self.document)
            for d in docs:
                release(d)
            return None, 0, bool(docs)
        rows: dict[int, tuple] = {}         # 같은 줄에서는 맨 왼쪽 버튼
        for s in seen:
            rows[s[0][1]] = min(rows.get(s[0][1], s), s)
        y = self._focus_y() if len(rows) > 1 else None
        best = min(rows.values(), key=lambda s: abs(s[0][1] - y)) if y is not None else max(rows.values(), key=lambda s: s[0][3])
        for s in seen:
            if s is not best:
                release(s[1])
        return best[1], len(rows), True


class Reader(threading.Thread):
    """화면이 멈추지 않게 읽기는 따로 돈다. Teams를 볼 때만 읽는다."""

    def __init__(self, corner: bool) -> None:
        super().__init__(daemon=True)
        self.corner = corner
        self.target: int | None = None
        self.spot: tuple | None = None      # (hwnd, 그때의 창 자리, 기준 버튼 자리 또는 None, 상태)
        self.found_ms = self.rect_ms = 0.0
        self.count = 0
        self.wish: int | None = None        # 이 창의 입력칸에 커서를 두라는 부탁
        self.ready: bool | None = None      # 그 답

    def run(self) -> None:
        try:
            self.watch()
        except Exception:       # 화면을 읽을 길이 없다. 버튼이 안 뜰 뿐이다
            note_error()

    def watch(self) -> None:
        uia, e, of, looked, blind = Uia(), None, None, 0.0, 0
        while True:
            hwnd = self.target
            if not hwnd:
                time.sleep(0.1)
                continue
            if self.wish:
                spot, want, self.wish = self.spot, self.wish, None
                try:
                    self.ready = bool(spot and spot[0] == want == hwnd and spot[2]) and uia.to_box(hwnd, spot[2])
                except OSError:
                    self.ready = False
            area = window_rect(hwnd)
            if self.corner:
                self.spot = (hwnd, area, None, "corner")
                time.sleep(0.1)
                continue
            try:
                if hwnd != of or e is None or time.monotonic() - looked > 1:
                    release(e)
                    e, t = None, time.perf_counter()
                    e, self.count, readable = uia.find(hwnd)
                    self.found_ms = (time.perf_counter() - t) * 1000
                    blind = 0 if readable or hwnd != of else blind + 1
                    of, looked = hwnd, time.monotonic()
                area, t = window_rect(hwnd), time.perf_counter()
                r = uia.rect(e) if e else None
                self.rect_ms = (time.perf_counter() - t) * 1000
                if area != window_rect(hwnd):       # 읽는 사이 창이 움직였다. 두 자리가 어긋나니 쓰지 않는다
                    time.sleep(0.01)
                    continue
                if r:
                    self.spot = (hwnd, area, r, "icon")
                elif blind >= 5:            # 글 상자가 없는 화면이 아니라, 아예 못 읽는 것
                    self.spot = (hwnd, area, None, "corner")
                else:
                    self.spot = (hwnd, area, None, "none")
            except OSError:                 # 대화를 바꾸는 등으로 사라졌다. 다시 찾는다
                release(e)
                e = None
            except Exception:
                note_error()
                e = None
            time.sleep(0.05 if e else 0.4)


class Layer:
    """Peddy의 Sprite를 쓰는 창 하나. 크기가 바뀌면 Sprite만 새로 만든다."""

    def __init__(self, root: tk.Tk) -> None:
        self.top = tk.Toplevel(root)
        self.top.withdraw()
        self.top.overrideredirect(True)
        self.top.geometry("1x1-9000-9000")
        self.top.update_idletasks()
        self.hwnd = int(self.top.wm_frame(), 16)
        win.only_show(self.top, False)      # 뜨기 전에 걸어야 처음 뜰 때도 쓰던 창에 포커스가 남는다
        self.top.deiconify()
        self.top.update()
        self.hwnd = int(self.top.wm_frame(), 16)
        self.sprite: win.Sprite | None = None
        self.last: tuple | None = None
        self.box: tuple[int, int, int, int] | None = None

    def show(self, x: int, y: int, img: Image.Image) -> None:
        if self.last and self.last[:2] == (x, y) and self.last[2] is img:
            return
        if not self.sprite or (self.sprite.w, self.sprite.h) != img.size:
            if self.sprite:
                self.sprite.close()
            self.sprite = win.Sprite(self.top, *img.size)
        self.sprite.show(x, y, win.pixels(img))
        self.last, self.box = (x, y, img), (x, y, x + img.width, y + img.height)

    def put_over(self, hwnd: int) -> None:
        """그 창 바로 위 층에 둔다. 그 창을 덮은 것은 이 창도 덮는다."""
        above = u.GetWindow(H(hwnd), 3)     # GW_HWNDPREV
        if above != self.hwnd:
            if not above or u.GetWindowLongW(H(above), -20) & 0x8:      # 위에는 늘 맨 위인 창뿐
                above = -2                                              # HWND_NOTOPMOST
            u.SetWindowPos(H(self.hwnd), H(above), 0, 0, 0, 0, 0x1 | 0x2 | 0x10)    # NOSIZE, NOMOVE, NOACTIVATE

    def hide(self) -> None:
        if self.box and self.sprite:
            self.sprite.show(-9000, -9000, bytes(self.sprite.w * self.sprite.h * 4), seen=False)
            self.last = self.box = None

    def on_top(self, x: int, y: int) -> bool:
        """이 점에서 다른 창에 가려지지 않았는지."""
        return u.GetAncestor(H(u.WindowFromPoint(w.POINT(x, y))), 2) == self.hwnd

    def holds(self, x: int, y: int, more: int = 0) -> bool:
        b = self.box
        return bool(b) and b[0] - more <= x < b[2] + more and b[1] - more <= y < b[3] + more


WHEEL = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, w.HWND, w.UINT, ctypes.c_size_t, ctypes.c_ssize_t)
u.SetWindowLongPtrW.restype = P
u.SetWindowLongPtrW.argtypes = [w.HWND, ctypes.c_int, P]
u.CallWindowProcW.restype = ctypes.c_ssize_t
u.CallWindowProcW.argtypes = [P, w.HWND, w.UINT, ctypes.c_size_t, ctypes.c_ssize_t]
gdi = ctypes.WinDLL("gdi32")
gdi.GetPixel.restype = w.DWORD


def on_wheel(hwnd: int, turn) -> object:
    """Tk는 포커스가 없는 창에 휠을 알려 주지 않는다. 그래서 창이 받는 것을 바로 듣는다. 돌려준 것을 들고 있어야 한다."""
    def proc(h, msg, a, b):
        if msg == 0x20A:
            try:
                turn(ctypes.c_short(a >> 16 & 0xFFFF).value / 120)
            except Exception:
                note_error()
            return 0
        return u.CallWindowProcW(before, h, msg, a, b)
    mine = WHEEL(proc)
    before = u.SetWindowLongPtrW(H(hwnd), -4, ctypes.cast(mine, P))
    return mine


def is_dark(hwnd: int, icon: tuple) -> bool | None:
    """Teams가 어두운 화면인지. 서식 버튼 구석의 바탕색 한 점만 본다. 가려져 있으면 None."""
    x, y = icon[0] + 2, icon[1] + 2
    if u.GetAncestor(H(u.WindowFromPoint(w.POINT(x, y))), 2) != hwnd:
        return None
    dc = u.GetDC(None)
    c = gdi.GetPixel(w.HDC(dc), x, y)
    u.ReleaseDC(None, w.HDC(dc))
    return None if c == 0xFFFFFFFF else (c & 255) * 3 + (c >> 8 & 255) * 6 + (c >> 16 & 255) < 1280


def dark_windows() -> bool:
    """Teams를 보기 전의 짐작: Windows의 앱 모드."""
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as key:
            return not winreg.QueryValueEx(key, "AppsUseLightTheme")[0]
    except OSError:
        return True


class App:
    SIZE = 28       # 버튼의 크기. 배율 100%일 때

    def __init__(self, args) -> None:
        self.args = args
        front = u.GetForegroundWindow()
        self.root = tk.Tk()
        self.root.report_callback_exception = lambda *_: note_error()
        self.wrong = 0      # 잇따라 난 오류
        self.root.withdraw()
        self.root.update_idletasks()
        u.SetForegroundWindow(H(front))     # Tk의 기본 창은 숨겨도 처음에 포커스를 가져간다. 바로 돌려준다
        self.pets = art.catalog((art.BUILT_IN,))        # 직접 넣은 캐릭터에는 이모티콘이 없다
        self.faces: dict[str, Image.Image] = {}
        coats = {}      # 무늬도 캐릭터 하나처럼: Inky-mackerel, Inky-cheese
        for name, pet in list(self.pets.items()):
            for colour in sorted(art.coats(pet)):
                one = f"{name}-{art.COATS[name][colour]}"
                coats.setdefault(name, {})[colour] = one
                self.pets[one] = art.coated(pet, colour)
        names = [n for n in self.pets if not any(n in ones.values() for ones in coats.values())]
        try:
            carry_over(TRIAL, KEEP)
        except OSError:
            note_error()
        self.book = Book(KEEP, store.SETTINGS, names, PICTURES, art.OLD_NAMES, coats)
        self.menu = Menu(self.book, self.face, self.pick)
        self.button, self.sheet = Layer(self.root), Layer(self.root)
        self.buttons: dict[tuple, Image.Image] = {}
        self.drawn: tuple | None = None     # (메뉴의 version, 배율, 어두운지), 그림
        self.dark, self.looked = dark_windows(), 0.0
        self.opened = False
        self.grab: tuple | None = None      # 버튼을 누른 점, 그때 버튼의 자리, 끌었는지, 전에 기억한 자리
        self.up = 0     # 누르고 있는 줄 아는데 단추가 올라가 있던 횟수
        self.now: tuple | None = None       # (기준 점, 배율, 상태)
        self.over = self.left = 0.0
        self.picked: tuple | None = None    # (이모티콘, 창, 누른 때)
        self.before: tuple | None = None    # 되돌릴 클립보드: (든 것, 우리가 쓴 번호, 예약)
        self.said_at = 0.0
        self.result = None
        self.parent = k.OpenProcess(0x100000, False, args.parent) if args.parent else None     # SYNCHRONIZE
        self.looked_around = self.had_teams = time.monotonic()
        self.log = open(args.log, "a", encoding="utf-8") if args.log else None
        self.said = None
        self.reader = Reader(args.corner)
        self.reader.start()
        t = self.button.top
        t.bind("<ButtonPress-1>", self.press)
        t.bind("<B1-Motion>", self.drag)
        t.bind("<ButtonRelease-1>", self.drop)
        for name, do in (("<ButtonPress-1>", self.menu.press), ("<ButtonRelease-1>", self.menu.release), ("<ButtonRelease-3>", self.menu.right)):
            self.sheet.top.bind(name, lambda e, do=do: self.opened and do(*self.spot(e.x_root, e.y_root)))
        self.wheels = [on_wheel(h, self.wheel) for h in {self.sheet.hwnd, self.sheet.top.winfo_id()}]
        if args.seconds:
            self.root.after(int(args.seconds * 1000), self.root.destroy)
        self.tick()
        self.root.mainloop()

    def face(self, name: str) -> Image.Image:
        if name not in self.faces:
            self.faces[name] = art.load(self.pets[name])
        return self.faces[name]

    def spot(self, x: int, y: int) -> tuple[float, float]:
        """화면의 점을 메뉴의 점으로."""
        b, scale = self.sheet.box or (0, 0), self.now[1] if self.now else 1
        return (x - b[0]) / scale - EDGE, (y - b[1]) / scale - EDGE

    def wheel(self, notches: float) -> None:
        p = w.POINT()
        u.GetCursorPos(ctypes.byref(p))
        if self.opened:
            self.menu.wheel(self.spot(p.x, p.y)[0], notches)

    # 자리는 기준 점에서 떨어진 만큼(배율 100%로 바꾼 값)으로 기억한다
    def away(self, state: str) -> tuple[float, float]:
        default = (-self.SIZE - 4, -self.SIZE / 2) if state == "icon" else (-350, -67)
        return tuple(self.book.moved.get(state, default))

    def press(self, e) -> None:
        if self.now and self.button.box:
            self.grab = e.x_root, e.y_root, *self.button.box[:2], False, dict(self.book.moved)

    def drag(self, e) -> None:
        if self.grab and self.now:
            dx, dy = e.x_root - self.grab[0], e.y_root - self.grab[1]
            if not self.grab[4] and max(abs(dx), abs(dy)) < 5 * self.now[1]:
                return
            self.grab = *self.grab[:4], True, self.grab[5]
            (ax, ay), scale, state = self.now
            x, y = self.within(self.grab[2] + dx, self.grab[3] + dy, scale)
            self.book.moved[state] = [(x - ax) / scale, (y - ay) / scale]
            self.close()

    def within(self, x: int, y: int, scale: float) -> tuple[int, int]:
        """버튼이 Teams 창 밖으로 나가 못 찾게 되지 않도록."""
        size = round(self.SIZE * scale)
        return win.clamp(x, y, size, size, window_rect(self.reader.target)) if self.reader.target else (x, y)

    def let_go(self) -> None:
        """끌던 것을 없던 일로. 버튼도 끌기 전 자리로 돌아간다."""
        if self.grab and self.grab[4]:
            self.book.moved = self.grab[5]
        self.grab = None
        self.menu.cancel()

    def watch(self) -> None:
        """단추를 놓은 것을 놓쳤으면(창이 바뀌는 등) 끌기를 그만둔다."""
        if not (self.grab or self.menu.held or self.menu.drag):
            self.up = 0
            return
        key = 2 if u.GetSystemMetrics(23) else 1        # 왼손잡이 설정
        self.up = 0 if u.GetAsyncKeyState(key) & 0x8000 else self.up + 1
        if self.up > 8:
            self.up = 0
            self.let_go()

    def drop(self, e) -> None:
        """끌었으면 그 자리를 기억하고, 누르기만 했으면 메뉴를 연다. 압정은 메뉴 안에서만 켜고, 켜져 있으면 닫는다."""
        if self.grab and self.grab[4]:
            self.book.save()
        elif self.grab and self.now:
            if self.menu.pinned:
                self.close()
                self.over = time.monotonic() + 0.6      # 마우스가 아직 버튼 위에 있으니 바로 다시 열지 않는다
            else:
                self.open()
        self.grab = None

    def open(self) -> None:
        if not self.opened:
            self.menu.open()
            self.opened = True
        self.left = time.monotonic()

    def close(self) -> None:
        self.opened = self.menu.pinned = False
        self.menu.cancel()
        self.sheet.hide()

    def pick(self, one: str) -> None:
        """누른 이모티콘을 넣기로 한다. 커서가 입력칸에 있는지 먼저 확인한다."""
        if self.now and self.reader.target and not self.picked:
            self.picked = one, self.reader.target, time.monotonic()
            self.reader.ready, self.reader.wish = None, self.reader.target

    def put(self) -> None:
        if not self.picked:
            return
        one, hwnd, since = self.picked
        ready = self.reader.ready
        if ready is None and time.monotonic() - since < 2:
            return
        self.picked = self.reader.wish = None
        if not ready:
            self.result = "no box"
        elif u.GetForegroundWindow() != hwnd:
            self.result = "not in front"
        else:
            mine = self.button.hwnd
            try:
                img = Image.open(self.book.path(one)).convert("RGBA")
                k = self.book.size / max(img.size)
                img = img.resize((round(img.width * k), round(img.height * k)), Image.LANCZOS)
                if self.before and u.GetClipboardSequenceNumber() == self.before[1]:
                    old = self.before[0]        # 잇따라 누르면 지금 든 것은 앞의 이모티콘이다
                else:
                    old = paste.read(mine)
                if self.before:
                    self.root.after_cancel(self.before[2])
                number = paste.write(mine, paste.picture(img))
                self.result = "pasted" if paste.ctrl_v() else "keys held"
                # Teams가 가져간 뒤에 되돌린다. 그사이 새로 복사한 것이 있으면 그대로 둔다
                self.before = old, number, self.root.after(1500, self.give_back)
            except OSError:
                self.result = "clipboard busy"
        if self.result == "pasted":
            self.book.used(one)
            if not self.menu.pinned:
                self.close()
        else:
            self.menu.tell({"no box": "입력칸을 찾지 못했어요", "keys held": "누르고 있는 키를 떼고 다시 눌러 주세요"}.get(self.result, "다시 눌러 주세요"))
            self.said_at = time.monotonic()

    def give_back(self) -> None:
        old, number, _ = self.before
        self.before = None
        if old is not None and u.GetClipboardSequenceNumber() == number:
            try:
                paste.write(self.button.hwnd, old)
            except OSError:
                pass

    def tick(self) -> None:
        """오류가 나도 다음 차례는 꼭 온다."""
        wait = 120
        try:
            if self.over_now():
                self.end()
                return
            wait = self.turn()
            self.wrong = 0
        except Exception:
            note_error()
            self.wrong += 1
            self.let_go()
            if self.wrong in (3, 30):       # 그 화면이 문제면 닫고 처음 화면으로
                try:
                    self.close()
                    self.menu.open()
                except Exception:
                    note_error()
            wait = 15 if self.wrong < 30 else 1000
        self.root.after(wait, self.tick)

    def over_now(self) -> bool:
        """Peddy가 끝났거나, 메뉴에서 껐거나, Teams가 없어졌는지. 1초에 한 번만 본다."""
        now = time.monotonic()
        if now - self.looked_around < 1:
            return False
        self.looked_around = now
        _teams.clear()          # 창 번호는 닫힌 뒤 다른 앱이 다시 쓸 수 있다
        if self.args.parent and not self.parent:
            return True
        if self.parent and k.WaitForSingleObject(w.HANDLE(self.parent), 0) != 0x102:       # WAIT_TIMEOUT: 아직 켜져 있다
            return True
        self.book.main()        # Peddy의 설정이 바뀌었으면 다시 읽는다
        if not self.book.on:
            return True
        if self.args.pin or u.FindWindowW(CLASS, None):
            self.had_teams = now
        return now - self.had_teams > GONE_S

    def end(self) -> None:
        if self.before:         # 빌려 쓴 클립보드를 되돌리고
            self.root.after_cancel(self.before[2])
            self.give_back()
        self.root.destroy()

    def turn(self) -> int:
        """한 번 갱신하고, 다음까지 쉴 시간을 준다."""
        hwnd = self.args.pin or u.GetForegroundWindow()
        mine = is_teams(hwnd) and not u.IsIconic(H(hwnd))
        self.reader.target = hwnd if mine else None
        spot, state = self.reader.spot, "hidden"
        if mine and spot and spot[0] == hwnd and spot[3] != "none":
            state = spot[3]
            old, new = spot[1], window_rect(hwnd)
            scale = u.GetDpiForWindow(H(hwnd)) / 96
            if state == "icon":    # 마지막으로 읽은 뒤 창이 움직인 만큼 먼저 따라간다
                r = spot[2]
                anchor = r[0] + new[2] - old[2], (r[1] + r[3]) // 2 + new[3] - old[3]
            else:
                anchor = new[2], new[3]
            self.now = anchor, scale, state
            dx, dy = self.away(state)
            x, y = self.within(round(anchor[0] + dx * scale), round(anchor[1] + dy * scale), scale)
            self.watch()
            if state == "icon" and time.monotonic() - self.looked > 2:
                self.looked = time.monotonic()
                dark = is_dark(hwnd, (r[0] + new[2] - old[2], r[1] + new[3] - old[3]))
                self.dark = self.dark if dark is None else dark
            self.button.show(x, y, self.picture(scale))
            self.button.put_over(hwnd)
            self.hover()
            if self.opened:
                self.lay(hwnd, scale)
        else:
            self.now = None
            self.let_go()
            self.button.hide()
            self.sheet.hide()       # 고정했으면 돌아왔을 때 그대로 다시 보인다
            self.opened = self.menu.pinned
        self.put()
        self.note(state, hwnd if mine else None)
        return 15 if mine else 120

    def picture(self, scale: float) -> Image.Image:
        key = self.book.main(), round(scale, 2), self.dark, self.opened
        if key not in self.buttons:
            self.buttons[key] = button(self.face(key[0]), scale, self.SIZE, self.dark, self.opened)
        return self.buttons[key]

    def hover(self) -> None:
        """버튼에 마우스를 올리면 열고, 벗어나면 닫는다. 고정했거나 끄는 중이면 그대로 둔다."""
        p = w.POINT()
        u.GetCursorPos(ctypes.byref(p))
        t = time.monotonic()
        on = self.button.holds(p.x, p.y) and self.button.on_top(p.x, p.y)
        if not self.opened:
            if self.grab or not on:
                self.over = max(self.over, t)
            elif t - self.over >= 0.15:
                self.open()
            return
        x, y = self.spot(p.x, p.y)
        near = bool(self.sheet.box) and -EDGE <= x < WIDE + EDGE and -EDGE <= y < TALL + EDGE
        if self.menu.drag or near and self.sheet.on_top(p.x, p.y):
            self.menu.move(x, y)
        else:
            self.menu.leave()
        if on or near or self.grab or self.menu.busy() or self.picked or not self.sheet.box:
            self.left = t
        elif t - self.left > 0.3:
            self.close()

    def lay(self, hwnd: int, scale: float) -> None:
        """메뉴를 버튼 위에. 시안처럼 버튼이 메뉴 가로의 가운데보다 조금 오른쪽에 온다."""
        if self.menu.say and time.monotonic() - self.said_at > 2.5:
            self.menu.tell("")
        self.menu.check()
        self.menu.creep()
        key = self.menu.version, scale, self.dark
        if not self.drawn or self.drawn[0] != key:
            self.drawn = key, self.menu.draw(scale, self.dark)
        else:
            self.menu.warm(scale)       # 그릴 것이 없을 때만
        img, b, e = self.drawn[1], self.button.box, round(EDGE * scale)
        info = (w.DWORD * 10)(40)
        u.GetMonitorInfoW(w.HANDLE(u.MonitorFromWindow(H(hwnd), 2)), info)
        area = [ctypes.c_int(v).value for v in info[5:9]]
        y = b[1] - round(9 * scale) - img.height + e
        if y + e < area[1]:
            y = b[3] + round(9 * scale) - e
        x, y = win.clamp(b[0] - round(201 * scale), y + e, img.width - 2 * e, img.height - 2 * e, area)
        self.sheet.show(x - e, y - e, img)
        self.sheet.put_over(self.button.hwnd)

    def note(self, state: str, hwnd: int | None) -> None:
        """상태가 바뀔 때만, 위치와 걸린 시간만 적는다."""
        line = {"state": state, "button": self.button.box, "menu": self.sheet.box, "view": self.menu.view if self.opened else None, "pinned": self.menu.pinned, "dark": self.dark,
                "window": window_rect(hwnd) if hwnd else None, "icon": self.reader.spot[2] if hwnd and self.reader.spot else None,
                "boxes": self.reader.count, "put": self.result, "hwnd": hwnd}
        if self.log and line != self.said:
            self.said = dict(line)
            self.log.write(json.dumps(line | {"t": round(time.time(), 2), "find_ms": round(self.reader.found_ms),
                                              "rect_ms": round(self.reader.rect_ms, 1)}) + "\n")
            self.log.flush()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--teams", action="store_true")
    ap.add_argument("--parent", type=int)       # Peddy의 번호. 그것이 끝나면 같이 끝난다
    ap.add_argument("--corner", action="store_true")
    ap.add_argument("--log")
    ap.add_argument("--pin", type=lambda v: int(v, 16))
    ap.add_argument("--seconds", type=float)
    u.SetProcessDpiAwarenessContext(P(-4))      # 모니터마다 배율이 달라도 진짜 점으로
    k.SetPriorityClass(w.HANDLE(-1), 0x4000)    # 낮은 우선순위
    store.HOME.mkdir(parents=True, exist_ok=True)
    try:
        App(ap.parse_args())
    except Exception:
        note_error()
        os._exit(1)     # Peddy가 조금 있다 다시 켜 본다
    os._exit(0)         # 읽는 스레드를 기다리지 않는다
