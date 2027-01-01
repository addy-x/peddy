"""그림을 클립보드로 지금 쓰는 입력칸에 붙여 넣고, 전에 복사해 둔 것을 되돌린다. Enter는 누르지 않는다."""
from __future__ import annotations

import ctypes
import io
import time
from ctypes import wintypes as w

from PIL import Image

u = ctypes.WinDLL("user32")
k = ctypes.WinDLL("kernel32")
P = ctypes.c_void_p
for fn, res, args in (
        (u.OpenClipboard, w.BOOL, [w.HWND]), (u.GetClipboardData, P, [w.UINT]), (u.SetClipboardData, P, [w.UINT, P]),
        (u.EnumClipboardFormats, w.UINT, [w.UINT]), (u.RegisterClipboardFormatW, w.UINT, [w.LPCWSTR]),
        (k.GlobalAlloc, P, [w.UINT, ctypes.c_size_t]), (k.GlobalLock, P, [P]), (k.GlobalUnlock, w.BOOL, [P]),
        (k.GlobalSize, ctypes.c_size_t, [P]), (k.GlobalFree, P, [P])):
    fn.restype, fn.argtypes = res, args
HANDLES = {2, 3, 9, 14, 0x80, 0x82, 0x83, 0x8E}      # 바이트가 아니라 그림 핸들인 것. 나머지에서 Windows가 다시 만든다
MOST = 64 << 20


class Busy(OSError):
    pass


def _open(hwnd: int) -> None:
    for _ in range(20):
        if u.OpenClipboard(w.HWND(hwnd)):
            return
        time.sleep(0.01)
    raise Busy("clipboard")


def read(hwnd: int) -> list[tuple[int, bytes]] | None:
    """지금 클립보드에 든 것. 너무 크거나 읽을 수 없으면 None."""
    _open(hwnd)
    try:
        found, total, kind = [], 0, u.EnumClipboardFormats(0)
        while kind:
            if kind not in HANDLES:
                h = u.GetClipboardData(kind)
                size = k.GlobalSize(h) if h else 0
                at = k.GlobalLock(h) if size else None
                if at:
                    total += size
                    if total > MOST:
                        k.GlobalUnlock(h)
                        return None
                    found.append((kind, ctypes.string_at(at, size)))
                    k.GlobalUnlock(h)
            kind = u.EnumClipboardFormats(kind)
        return found
    finally:
        u.CloseClipboard()


def write(hwnd: int, items: list[tuple[int, bytes]]) -> int:
    """클립보드를 이것으로 바꾸고, 바뀐 번호를 준다."""
    _open(hwnd)
    try:
        u.EmptyClipboard()
        for kind, data in items:
            h = k.GlobalAlloc(0x2, max(1, len(data)))
            ctypes.memmove(k.GlobalLock(h), data, len(data))
            k.GlobalUnlock(h)
            if not u.SetClipboardData(kind, h):
                k.GlobalFree(h)
    finally:
        u.CloseClipboard()
    return u.GetClipboardSequenceNumber()


def picture(img: Image.Image) -> list[tuple[int, bytes]]:
    """PNG(투명한 곳 그대로)와, 그것을 모르는 앱을 위한 흰 바탕 그림. 클립보드 기록에는 남지 않게 한다."""
    png, bmp, flat = io.BytesIO(), io.BytesIO(), Image.new("RGB", img.size, "white")
    img.save(png, "PNG")
    flat.paste(img, mask=img.getchannel("A"))
    flat.save(bmp, "BMP")
    return [(u.RegisterClipboardFormatW("PNG"), png.getvalue()), (8, bmp.getvalue()[14:]),
            (u.RegisterClipboardFormatW("ExcludeClipboardContentFromMonitorProcessing"), b"\0")]


class _KEY(ctypes.Structure):
    _fields_ = [("vk", w.WORD), ("scan", w.WORD), ("flags", w.DWORD), ("time", w.DWORD), ("extra", P)]


class _INPUT(ctypes.Structure):
    _fields_ = [("type", w.DWORD), ("key", _KEY), ("pad", ctypes.c_ubyte * 8)]


def ctrl_v() -> bool:
    """Ctrl+V. Shift, Ctrl, Alt, Windows 키를 누르고 있으면 다른 단축키가 되니 하지 않는다."""
    if any(u.GetAsyncKeyState(v) & 0x8000 for v in (0x10, 0x11, 0x12, 0x5B, 0x5C)):
        return False
    keys = (_INPUT * 4)(*(_INPUT(1, _KEY(vk, 0, up, 0, None)) for vk, up in ((0x11, 0), (0x56, 0), (0x56, 2), (0x11, 2))))
    return u.SendInput(4, keys, ctypes.sizeof(_INPUT)) == 4
