"""The emoticon button in Teams, as a small program of its own that Peddy starts: `Peddy.exe --teams`.

It reads the screen of another app and borrows the clipboard. Apart from the pet, none of that can slow it down or end it, and
on screens with different scales it can use the real pixels, which the pet's windows do not.

Keeper is Peddy's side: it starts the program while Teams is there, and again if it ended with an error. The program ends by
itself when Peddy ends, when it is switched off in the tray menu or when Teams is gone (teams/button.py).
"""
from __future__ import annotations

import ctypes
import logging
import os
import sys
import time
from ctypes import wintypes
from pathlib import Path

from .. import store

log = logging.getLogger("peddy")

FLAG = "--teams"
CLASS = "TeamsWebView"              # of the windows of Teams
AGAIN_S = (10, 60, 600, 3600)       # after one, two, ... errors in a row
FINE_S = 600                        # having run so long, the errors before do not count


def command() -> list[str]:
    exe, parent = Path(sys.executable), ("--parent", str(os.getpid()))
    if getattr(sys, "frozen", False):
        return [str(exe), FLAG, *parent]
    w, root = exe.with_name("pythonw.exe"), Path(__file__).resolve().parent.parent.parent
    return [str(w if w.is_file() else exe), "-m", "peddy", "--cwd", str(root), FLAG, *parent]


def there() -> bool:
    """Whether Teams has a window, also a hidden one."""
    u = ctypes.WinDLL("user32")
    u.FindWindowW.restype = wintypes.HWND
    return bool(u.FindWindowW(CLASS, None))


def launch():
    from ..win import launch
    return launch(command(), store.HOME)        # not from its own folder, which an update replaces


class Keeper:
    def __init__(self, launch=launch, there=there, clock=time.monotonic) -> None:
        self.launch, self.there, self.clock = launch, there, clock
        self.child, self.since, self.again, self.errors = None, 0.0, 0.0, 0

    def tick(self, on: bool) -> None:
        now = self.clock()
        if self.child:
            code = self.child.poll()
            if code is None:
                return
            self.child = None
            if code:
                self.failed(f"ended with {code}", now)
        if on and now >= self.again and self.there():
            self.since = now
            try:
                self.child = self.launch()
            except OSError as e:
                self.failed(f"did not start: {e}", now)

    def failed(self, how: str, now: float) -> None:
        self.errors = 1 if now - self.since > FINE_S else self.errors + 1
        wait = AGAIN_S[min(self.errors, len(AGAIN_S)) - 1]
        self.again = now + wait
        log.info("the button in Teams %s; again in %s s", how, wait)
