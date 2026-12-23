"""Where the pet gets what it says. To add an app: a module here with a class like base.Source, and one entry in
SOURCES. A source only reads what the other app has saved."""
from __future__ import annotations

import logging

from .ai_battery import AIBattery
from .base import Item, Source

SOURCES: tuple[Source, ...] = (AIBattery(),)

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
