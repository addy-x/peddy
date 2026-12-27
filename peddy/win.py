"""The Windows calls: where the screen and the taskbar are, and a window that is drawn with soft edges."""
from __future__ import annotations

import ctypes
import os
import subprocess
import sys
import tkinter as tk
from ctypes import wintypes

from PIL import Image


def clamp(x: int, y: int, w: int, h: int, area: tuple[int, int, int, int]) -> tuple[int, int]:
    left, top, right, bottom = area
    return max(left, min(x, right - w)), max(top, min(y, bottom - h))


def keep_above_taskbar(hwnd: int) -> bool:
    """Clicking the taskbar raises it over the pet. If one is above `hwnd`, put `hwnd` right on top
    of it, and no higher, so menus and other windows above the taskbar still cover the pet."""
    u = ctypes.windll.user32
    u.GetWindow.restype = wintypes.HWND
    u.GetWindow.argtypes = [wintypes.HWND, wintypes.UINT]
    u.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND] + [ctypes.c_int] * 4 + [wintypes.UINT]
    name = ctypes.create_unicode_buffer(64)
    above, found = u.GetWindow(hwnd, 3), None  # GW_HWNDPREV
    for _ in range(500):  # the order can change while walking it
        if not above:
            break
        u.GetClassNameW(wintypes.HWND(above), name, 64)
        if name.value in ("Shell_TrayWnd", "Shell_SecondaryTrayWnd"):
            found = above
        above = u.GetWindow(above, 3)
    if not found:
        return False
    after = u.GetWindow(found, 3) or -1    # HWND_TOPMOST when the taskbar is the very top
    u.SetWindowPos(hwnd, after, 0, 0, 0, 0, 0x1 | 0x2 | 0x10)  # NOSIZE, NOMOVE, NOACTIVATE
    return True


class Space:
    """The space bar while the pet is held. Its window never has the keyboard, so the key is asked for; meanwhile it does
    not reach the app you are in."""
    KEY, ID = 0x20, 1

    def __init__(self) -> None:
        self.u = ctypes.windll.user32
        self.ours = bool(self.u.RegisterHotKey(None, self.ID, 0x4000, self.KEY))   # if not, it also types a space
        self.down = bool(self.u.GetAsyncKeyState(self.KEY) & 0x8000)

    def pressed(self) -> bool:
        """Whether it has gone down since the last call, however short."""
        state, before = self.u.GetAsyncKeyState(self.KEY), self.down
        self.down = bool(state & 0x8000)
        return not before and bool(state & 0x8001)

    def close(self) -> None:
        if self.ours:
            self.u.UnregisterHotKey(None, self.ID)
            self.ours = False


def monitors() -> list[tuple[int, int, int, int]]:
    """The areas of all monitors, the main one first."""
    found: list[tuple[int, int, int, int]] = []
    proc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HANDLE, wintypes.HANDLE, ctypes.POINTER(wintypes.RECT), wintypes.LPARAM)

    def add(_, __, r, ___) -> bool:
        found.append((r.contents.left, r.contents.top, r.contents.right, r.contents.bottom))
        return True
    ctypes.windll.user32.EnumDisplayMonitors(None, None, proc(add), 0)
    return sorted(found, key=lambda a: a[:2] != (0, 0))


class _LASTINPUT(ctypes.Structure):
    _fields_ = [("size", wintypes.UINT), ("time", wintypes.DWORD)]


def away_seconds() -> float:
    """Since the last key press or mouse move."""
    info = _LASTINPUT(size=8)
    if not ctypes.windll.user32.GetLastInputInfo(ctypes.byref(info)):
        return 0.0
    return ((ctypes.windll.kernel32.GetTickCount() - info.time) & 0xFFFFFFFF) / 1000


def only_show(top: tk.Toplevel, through: bool) -> None:
    """The window never takes the keyboard; with `through`, clicks go to what is behind it."""
    u, _ = _win32()
    hwnd = int(top.wm_frame(), 16)
    # LAYERED, NOACTIVATE, TOOLWINDOW, and TRANSPARENT to let clicks through
    u.SetWindowLongW(hwnd, -20, u.GetWindowLongW(hwnd, -20) | 0x80000 | (0x20 if through else 0) | 0x8000000 | 0x80)


def file_version(path) -> str:
    """'0.3.0', the version written into a program; '' if there is none."""
    v, size, info = ctypes.WinDLL("version"), wintypes.UINT(), ctypes.c_void_p()
    data = ctypes.create_string_buffer(v.GetFileVersionInfoSizeW(str(path), None) or 1)
    if not v.GetFileVersionInfoW(str(path), 0, len(data), data) or \
            not v.VerQueryValueW(data, "\\", ctypes.byref(info), ctypes.byref(size)) or size.value < 52:
        return ""
    high, low = (ctypes.c_uint32 * 13).from_address(info.value)[2:4]     # of VS_FIXEDFILEINFO
    parts = [high >> 16, high & 0xFFFF, low >> 16, low & 0xFFFF]
    return ".".join(map(str, parts if parts[3] else parts[:3])) if any(parts) else ""


def running(mutex: str) -> bool:
    """Whether the program that holds this name runs."""
    k = ctypes.WinDLL("kernel32")
    k.OpenMutexW.restype, k.OpenMutexW.argtypes = wintypes.HANDLE, [wintypes.DWORD, wintypes.BOOL, wintypes.LPCWSTR]
    k.CloseHandle.argtypes = [wintypes.HANDLE]
    handle = k.OpenMutexW(0x100000, False, mutex)   # SYNCHRONIZE
    if handle:
        k.CloseHandle(handle)
    return bool(handle)


def launch(command: list[str], folder) -> subprocess.Popen:
    """Start another program, free of what PyInstaller has set for this one. `folder` must not be one that is to be replaced:
    Windows does not let go of the folder a program is in."""
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith(("_PYI", "_MEI", "TCL_LIBRARY", "TK_LIBRARY"))}
    env["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
    k, ours = ctypes.WinDLL("kernel32"), getattr(sys, "_MEIPASS", None)
    k.SetDllDirectoryW.argtypes = [wintypes.LPCWSTR]
    k.SetDllDirectoryW(None)        # a new process would inherit it
    try:
        return subprocess.Popen(command, cwd=str(folder), env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL, creationflags=0x200 | 0x08000000)   # own group, no console
    finally:
        if ours:
            k.SetDllDirectoryW(ours)


RUN = r"Software\Microsoft\Windows\CurrentVersion\Run"
APPROVED = r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run"


def starts_with_windows(name: str) -> list:
    """What the two keys say about an app that starts with Windows, for `start_with_windows`: the command or None, and the
    mark of Task Manager as a list of bytes or None."""
    import winreg
    said = []
    for key in (RUN, APPROVED):
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key) as k:
                said.append(winreg.QueryValueEx(k, name)[0])
        except OSError:
            said.append(None)
    return [said[0] if isinstance(said[0], str) else None, list(said[1]) if isinstance(said[1], bytes) else None]


def start_with_windows(name: str, was: list) -> None:
    """Put it back. A command that is there now stays, since it leads to the new version."""
    import winreg
    command, mark = (*was, None, None)[:2]
    if command is None:
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN, 0, winreg.KEY_SET_VALUE) as k:
                winreg.DeleteValue(k, name)
        except OSError:
            pass
    if mark:
        with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, APPROVED, 0, winreg.KEY_SET_VALUE) as k:
            winreg.SetValueEx(k, name, 0, winreg.REG_BINARY, bytes(mark))


class _BLEND(ctypes.Structure):
    _fields_ = [("op", ctypes.c_ubyte), ("flags", ctypes.c_ubyte), ("alpha", ctypes.c_ubyte), ("format", ctypes.c_ubyte)]


class _BITMAPINFO(ctypes.Structure):
    _fields_ = [("size", wintypes.DWORD), ("width", wintypes.LONG), ("height", wintypes.LONG),
                ("planes", wintypes.WORD), ("bits", wintypes.WORD), ("compression", wintypes.DWORD),
                ("image", wintypes.DWORD), ("xppm", wintypes.LONG), ("yppm", wintypes.LONG),
                ("used", wintypes.DWORD), ("important", wintypes.DWORD), ("colours", wintypes.DWORD * 3)]


def _win32():
    """user32 and gdi32 of our own, so the types set here do not touch the ones above."""
    u, g = ctypes.WinDLL("user32", use_last_error=True), ctypes.WinDLL("gdi32", use_last_error=True)
    H, P = wintypes.HANDLE, ctypes.c_void_p
    for fn, res, args in (
            (u.GetDC, H, [H]), (u.ReleaseDC, ctypes.c_int, [H, H]),
            (u.UpdateLayeredWindow, wintypes.BOOL, [H, H, P, P, H, P, wintypes.DWORD, P, wintypes.DWORD]),
            (u.GetWindowLongW, wintypes.LONG, [H, ctypes.c_int]),
            (u.SetWindowLongW, wintypes.LONG, [H, ctypes.c_int, wintypes.LONG]),
            (u.FindWindowExW, H, [H, H, wintypes.LPCWSTR, wintypes.LPCWSTR]), (u.GetForegroundWindow, H, []),
            (u.GetWindowRect, wintypes.BOOL, [H, P]), (u.GetClassNameW, ctypes.c_int, [H, wintypes.LPWSTR, ctypes.c_int]),
            (g.CreateCompatibleDC, H, [H]), (g.DeleteDC, wintypes.BOOL, [H]),
            (g.CreateDIBSection, H, [H, P, wintypes.UINT, P, H, wintypes.DWORD]),
            (g.SelectObject, H, [H, H]), (g.DeleteObject, wintypes.BOOL, [H])):
        fn.restype, fn.argtypes = res, args
    return u, g


class Sprite:
    """Draws pictures with soft edges into a Tk window. See-through pixels let clicks pass."""

    def __init__(self, top: tk.Toplevel, width: int, height: int) -> None:
        self.u, self.g = _win32()
        self.w, self.h = width, height
        self.hwnd = int(top.wm_frame(), 16)
        style = self.u.GetWindowLongW(self.hwnd, -20) & ~0x80000
        self.u.SetWindowLongW(self.hwnd, -20, style)  # layered off and on again: it may have been set up another way
        # LAYERED, NOACTIVATE (a click leaves the keyboard with the app you are in), TOOLWINDOW (not in Alt+Tab)
        self.u.SetWindowLongW(self.hwnd, -20, style | 0x80000 | 0x8000000 | 0x80)
        self.dc = self.g.CreateCompatibleDC(None)
        info = _BITMAPINFO(size=40, width=width, height=-height, planes=1, bits=32)
        self.bits = ctypes.c_void_p()
        self.bitmap = self.g.CreateDIBSection(None, ctypes.byref(info), 0, ctypes.byref(self.bits), None, 0)
        if not self.dc or not self.bitmap:
            raise ctypes.WinError(ctypes.get_last_error())
        self.before = self.g.SelectObject(self.dc, self.bitmap)

    def show(self, x: int, y: int, pixels: bytes, seen: bool = True) -> None:
        ctypes.memmove(self.bits, pixels, self.w * self.h * 4)
        blend = _BLEND(0, 0, 255 if seen else 0, 1)
        if not self.u.UpdateLayeredWindow(
                self.hwnd, None, ctypes.byref(wintypes.POINT(x, y)), ctypes.byref(wintypes.SIZE(self.w, self.h)),
                self.dc, ctypes.byref(wintypes.POINT(0, 0)), 0, ctypes.byref(blend), 2):  # ULW_ALPHA
            raise ctypes.WinError(ctypes.get_last_error())

    def close(self) -> None:
        self.g.SelectObject(self.dc, self.before)
        self.g.DeleteObject(self.bitmap)
        self.g.DeleteDC(self.dc)


def pixels(img: Image.Image) -> bytes:
    """What UpdateLayeredWindow takes: blue, green, red, alpha, with the colours multiplied by alpha."""
    r, g, b, a = img.convert("RGBa").split()
    return Image.merge("RGBA", (b, g, r, a)).tobytes()


def bitmap(img: Image.Image) -> int:
    """A Windows bitmap with see-through parts, e.g. for a menu. It stays until DeleteObject."""
    class Header(ctypes.Structure):
        _fields_ = [("size", wintypes.DWORD), ("width", wintypes.LONG), ("height", wintypes.LONG),
                    ("planes", wintypes.WORD), ("bits", wintypes.WORD), ("rest", wintypes.DWORD * 6)]
    g = ctypes.WinDLL("gdi32")      # an own one, so its types do not get in the way of others
    g.CreateDIBSection.restype = wintypes.HBITMAP
    g.CreateDIBSection.argtypes = [wintypes.HDC, ctypes.POINTER(Header), wintypes.UINT,
                                   ctypes.POINTER(ctypes.c_void_p), wintypes.HANDLE, wintypes.DWORD]
    header, bits = Header(ctypes.sizeof(Header), img.width, -img.height, 1, 32), ctypes.c_void_p()
    handle = g.CreateDIBSection(None, ctypes.byref(header), 0, ctypes.byref(bits), None, 0)
    if not handle:
        raise OSError("no bitmap")
    data = pixels(img)
    ctypes.memmove(bits, data, len(data))
    return handle
