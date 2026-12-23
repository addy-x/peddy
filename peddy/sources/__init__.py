"""Where the pet gets what it says. To add an app: a module here with a class like base.Source, and one entry in
SOURCES. A source only reads what the other app has saved."""
from __future__ import annotations

import logging

from .ai_battery import AIBattery
from .base import Item, News, Source
from .claude_code import ClaudeAnswers
from .clock import Clock

_battery = AIBattery()
SOURCES: tuple[Source, ...] = (Clock(), _battery)

# these speak up when something has happened; the name is the setting that switches them off
NEWS: dict[str, News] = {"usage": _battery, "answers": ClaudeAnswers()}

log = logging.getLogger("peddy")
_failing: set[str] = set()


def read_all(sources: tuple[Source, ...] | None = None) -> list[Item]:
    """The items of all sources in order. One that fails says so in the bubble and does not stop the others."""
    items: list[Item] = []
    for source in SOURCES if sources is None else sources:
        try:
            items += source.read()
            _failing.discard(source.name)
        except Exception:  # noqa: BLE001 - another app's file may hold anything
            if source.name not in _failing:  # once, not every few seconds
                _failing.add(source.name)
                log.exception("source %s", source.name)
            items.append(Item(source.name, ("값을 읽지 못했어요",)))
    return items


def read_news() -> list[tuple[str, Item]]:
    """What has happened since the last call, each with its name in NEWS."""
    items: list[tuple[str, Item]] = []
    for name, source in NEWS.items():
        try:
            items += [(name, item) for item in source.news()]
            _failing.discard(source.name)
        except Exception:  # noqa: BLE001 - as above; there is nothing to show then
            if source.name not in _failing:
                _failing.add(source.name)
                log.exception("news %s", source.name)
    return items
