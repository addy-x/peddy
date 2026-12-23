"""What AI Battery has saved about the Gemini and Claude quotas. Read only: AI Battery does the asking, so the
numbers are as new as its last reading, and nothing here uses the network or a token.

~/.claude/jam-usage.json     Gemini and Antigravity
~/.claude/claude-usage.json  the Claude plan
~/.claude/ai-battery.json    its settings: a ring hidden there is left out here too
"""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from ..store import read_json
from .base import Item

WINDOWS = {"5h": "5시간", "weekly": "주간"}
# title, and AI Battery's colours for it (light theme, dark theme)
QUOTAS = {"gemini": ("Gemini", ("#0068d9", "#4da3ff")),
          "ag": ("Antigravity Claude·GPT", ("#8a3fd1", "#bf8cff")),
          "claude": ("Claude (구독)", ("#b9502b", "#e8855f"))}
# AI Battery reads Claude every 5 minutes, so an older value means it is not running or cannot read. The other two
# are read only when they are used, and do not change in between
CLAUDE_STALE_MIN = 20


def _when(text) -> datetime | None:
    if not text:
        return None
    try:
        t = datetime.fromisoformat(str(text).replace("Z", "+00:00"))
    except ValueError:
        return None
    return t if t.tzinfo else t.astimezone()


def until(t: datetime, now: datetime) -> str:
    """'2시간 5분 뒤' / '3일 4시간 뒤'."""
    m = int((t - now).total_seconds() // 60)
    if m < 1:
        return "곧"
    d, h, mm = m // 1440, (m % 1440) // 60, m % 60
    return f"{d}일 {h}시간 뒤" if d else f"{h}시간 {mm}분 뒤" if h else f"{mm}분 뒤"


def _item(quota: str, windows, at: datetime | None, now: datetime) -> Item:
    title, colour = QUOTAS[quota]
    left, lines = {}, {}
    for w in windows or []:
        name, rem = w.get("window"), w.get("remaining")
        if name not in WINDOWS or rem is None:
            continue
        resets = _when(w.get("resets_at"))
        if resets and resets <= now:  # reset since it was read: full again
            rem, resets = 1.0, None
        left[name] = max(0.0, min(1.0, float(rem)))
        lines[name] = (f"{WINDOWS[name]} {round(left[name] * 100)}% 남음"
                       + (f" · {until(resets, now)} 초기화" if resets else ""))
    if not left:
        return Item(title, ("아직 읽은 값이 없어요",), None, colour)
    if quota == "claude" and (at is None or (now - at).total_seconds() > CLAUDE_STALE_MIN * 60):
        title += " · 오래된 값"
    return Item(title, tuple(lines[n] for n in WINDOWS if n in lines), min(left.values()), colour)


class AIBattery:
    name = "AI Battery"

    def __init__(self, folder: Path | None = None) -> None:
        self.folder = folder or Path.home() / ".claude"

    def read(self, now: datetime | None = None) -> list[Item]:
        now = now or datetime.now(timezone.utc)
        jam, claude = read_json(self.folder / "jam-usage.json"), read_json(self.folder / "claude-usage.json")
        groups = {}
        for g in jam.get("groups") or []:
            name = str(g.get("name") or "").lower()
            quota = "gemini" if name.startswith("gemini") else "ag" if name.startswith("claude") else None
            groups.setdefault(quota, g.get("windows"))
        found = {"gemini": _item("gemini", groups.get("gemini"), _when(jam.get("at")), now)}
        if "ag" in groups:  # like in AI Battery, only once agy has reported it
            found["ag"] = _item("ag", groups["ag"], _when(jam.get("at")), now)
        found["claude"] = _item("claude", claude.get("windows"), _when(claude.get("at")), now)
        hidden = read_json(self.folder / "ai-battery.json").get("hide") or []
        return [item for quota, item in found.items() if quota not in hidden]
