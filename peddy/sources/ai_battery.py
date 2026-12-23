"""What AI Battery has saved about the Gemini and Claude quotas. Read only: AI Battery does the asking, so the
numbers are as new as its last reading, and nothing here uses the network or a token.

~/.claude/jam-usage.json     Gemini and Antigravity
~/.claude/claude-usage.json  the Claude plan
~/.claude/ai-battery.json    its settings: a ring hidden there is left out here too
~/.claude/ai-battery-status.json  which services are connected: "on", "login" (only a new sign-in helps) or "off"

AI Battery alone decides what is connected (its connection.py); the bubble shows the same ones. An AI Battery from
before that file, or none at all: then a quota is shown once it has a value, and one with nothing saved is left out.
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
STATUS_OLD_MIN = 20      # AI Battery writes the states every 5 minutes; a reading this much newer has outlived them
SOON_MIN = 10            # this long before a reset the pet says so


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


def _left(windows, now: datetime) -> dict[str, tuple[float, datetime | None]]:
    """window -> (what is left of it, 0 to 1; when it is full again)"""
    left = {}
    for w in windows or []:
        name, rem = w.get("window"), w.get("remaining")
        if name not in WINDOWS or rem is None:
            continue
        resets = _when(w.get("resets_at"))
        if resets and resets <= now:  # reset since it was read: full again
            rem, resets = 1.0, None
        left[name] = max(0.0, min(1.0, float(rem))), resets
    return {n: left[n] for n in WINDOWS if n in left}


def _line(window: str, rem: float, resets: datetime | None, now: datetime) -> str:
    return f"{WINDOWS[window]} {round(rem * 100)}% 남음" + (f" · {until(resets, now)} 초기화" if resets else "")


def _item(quota: str, windows, at: datetime | None, state: str | None, now: datetime) -> Item | None:
    title, colour = QUOTAS[quota]
    if state == "login":
        return Item(title, ("다시 로그인이 필요해요",), None, colour, gauge=(None, None), mark="!")
    left = _left(windows, now)
    if not left:   # connected, but not read yet
        return Item(title, ("아직 읽은 값이 없어요",), None, colour, gauge=(None, None)) if state else None
    if quota == "claude" and (at is None or (now - at).total_seconds() > CLAUDE_STALE_MIN * 60):
        title += " · 오래된 값"
    return Item(title, tuple(_line(n, *v, now) for n, v in left.items()), min(v[0] for v in left.values()), colour,
                gauge=tuple(left[n][0] if n in left else None for n in WINDOWS))


class AIBattery:
    name = "AI Battery"

    def __init__(self, folder: Path | None = None) -> None:
        self.folder = folder or Path.home() / ".claude"
        self.percent: dict[tuple[str, str], int] = {}   # (quota, window) -> as last seen
        self.soon: set[tuple[str, str]] = set()         # its coming reset has been said

    def quotas(self) -> dict[str, tuple]:
        """quota -> (its windows, when they were read, "on" or "login" or None if AI Battery has not said), without
        those that are not connected or hidden in AI Battery"""
        jam, claude = read_json(self.folder / "jam-usage.json"), read_json(self.folder / "claude-usage.json")
        groups = {}
        for g in jam.get("groups") or []:
            name = str(g.get("name") or "").lower()
            quota = "gemini" if name.startswith("gemini") else "ag" if name.startswith("claude") else None
            groups.setdefault(quota, g.get("windows"))
        found = {"gemini": (groups.get("gemini"), _when(jam.get("at")))}
        if "ag" in groups:  # like in AI Battery, only once agy has reported it
            found["ag"] = groups["ag"], _when(jam.get("at"))
        found["claude"] = claude.get("windows"), _when(claude.get("at"))
        hidden = read_json(self.folder / "ai-battery.json").get("hide") or []
        status = read_json(self.folder / "ai-battery-status.json")
        states, said = status.get("quotas"), _when(status.get("at"))
        shown = {}
        for quota, (windows, at) in found.items():
            state = states.get(quota) if isinstance(states, dict) and said else None
            if state and at and (at - said).total_seconds() > STATUS_OLD_MIN * 60:
                state = None   # left behind by an AI Battery that no longer runs, or was replaced by an older one
            if state != "off" and quota not in hidden:
                shown[quota] = windows, at, state
        return shown

    def read(self, now: datetime | None = None) -> list[Item]:
        now = now or datetime.now(timezone.utc)
        items = [_item(quota, *found, now) for quota, found in self.quotas().items()]
        return [item for item in items if item]

    def news(self, now: datetime | None = None) -> list[Item]:
        """The windows whose percentage has changed, and once each that will soon be full again."""
        now = now or datetime.now(timezone.utc)
        items = []
        for quota, (windows, _, state) in self.quotas().items():
            if state == "login":
                continue
            lines = []
            for name, (rem, resets) in _left(windows, now).items():
                key, percent = (quota, name), round(rem * 100)
                before = self.percent.get(key)
                self.percent[key] = percent
                near = resets is not None and percent < 100 and (resets - now).total_seconds() <= SOON_MIN * 60
                if before is not None and (percent != before or near and key not in self.soon):
                    lines.append(_line(name, rem, resets, now))
                if before is not None and near:
                    self.soon.add(key)
                elif not near:
                    self.soon.discard(key)
            if lines:
                items.append(Item(QUOTAS[quota][0], tuple(lines), None, QUOTAS[quota][1]))
        return items
