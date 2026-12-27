"""Light and dark colours of the bubble, following the Windows app mode. Text is at least 4.5:1 on `bg`
(tests/test_theme.py checks it)."""
from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Theme:
    dark: bool
    bg: str
    border: str
    text: str
    track: str    # the empty part of a bar
    warn: str     # a bar with little left
    low: str      # one with almost nothing left, and the line that says the pet is resting


DARK = Theme(True, bg="#1c1c1e", border="#3a3a3c", text="#f5f5f7", track="#3a3a3c", warn="#ffd426", low="#ff6961")
LIGHT = Theme(False, bg="#ffffff", border="#d1d1d6", text="#1c1c1e", track="#e5e5ea", warn="#856000", low="#d01f17")

NEW = ("#1a7a3a", "#4cd471")    # titles and buttons about new versions, on the light and on the dark theme


def current() -> Theme:
    """Settings > Personalisation > Colours; dark if that is unknown."""
    if os.name != "nt":
        return DARK
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as k:
            return LIGHT if winreg.QueryValueEx(k, "AppsUseLightTheme")[0] else DARK
    except OSError:
        return DARK
