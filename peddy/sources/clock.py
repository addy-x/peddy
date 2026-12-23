"""The date and the time."""
from __future__ import annotations

from datetime import datetime

from .base import Item


def hour_name(hour: int) -> str:
    """'오후 3시', '낮 12시', '밤 12시'."""
    return {0: "밤 12시", 12: "낮 12시"}.get(hour, f"{'오전' if hour < 12 else '오후'} {hour % 12}시")


class Clock:
    name = "시계"

    def read(self, now: datetime | None = None) -> list[Item]:
        now = now or datetime.now()
        half = "오전" if now.hour < 12 else "오후"
        return [Item("지금", (f"{now.month}월 {now.day}일 {'월화수목금토일'[now.weekday()]}요일 "
                              f"{half} {now.hour % 12 or 12}:{now.minute:02}",))]
