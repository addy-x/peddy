"""Where the pet may be: along the top edge of the taskbars of all monitors, joined into one long track from left to right."""
from __future__ import annotations

from dataclasses import dataclass

BLEND = 40       # over this distance the pet climbs to a neighbour taskbar that is higher or lower


@dataclass(frozen=True)
class Strip:
    left: int
    right: int
    ground: int   # the top edge of the taskbar; the bottom of the screen if it is hidden or at another side
    area: tuple[int, int, int, int]   # the whole monitor


def strips(monitors: list[tuple], bars: list[tuple]) -> list[Strip]:
    """One strip for each monitor that has a taskbar, from left to right; for the first monitor if none has."""
    found = []
    for area in monitors:
        left, top, right, bottom = area
        bar = next((b for b in bars if left <= (b[0] + b[2]) / 2 < right and top <= (b[1] + b[3]) / 2 < bottom + 60), None)
        if bar is None:
            continue
        lies = bar[2] - bar[0] > bar[3] - bar[1] and bar[1] > (top + bottom) / 2 and bar[1] < bottom - 8
        found.append(Strip(left, right, bar[1] if lies else bottom, area))
    if not found:
        left, _, right, bottom = monitors[0]
        found = [Strip(left, right, bottom, monitors[0])]
    return sorted(found, key=lambda s: (s.left, s.ground))


class Track:
    """0 is the left end of the first strip, `length` the right end of the last one; monitors that do not touch
    are joined too, so the pet leaves at one edge and comes in at the other."""

    def __init__(self, found: list[Strip]) -> None:
        self.strips = found
        self.starts, at = [], 0
        for s in found:
            self.starts.append(at)
            at += s.right - s.left
        self.length = at

    def at(self, t: float) -> tuple[float, float, Strip]:
        """(x on the screen, ground, strip) at this place of the track."""
        i = max(i for i, start in enumerate(self.starts) if start <= max(0, t))
        s = self.strips[i]
        x, ground = s.left + t - self.starts[i], float(s.ground)
        for j, edge in ((i - 1, s.left), (i + 1, s.right)):
            if 0 <= j < len(self.strips) and abs(x - edge) < BLEND:
                o = self.strips[j]
                if edge in (o.left, o.right):
                    part = 0.5 - 0.5 * abs(x - edge) / BLEND   # half way at the edge itself
                    ground += (o.ground - s.ground) * part
        return x, ground, s

    def nearest(self, x: float, y: float) -> float:
        """The place of the track closest to a point of the screen."""
        def far(i: int) -> float:
            s = self.strips[i]
            return max(s.left - x, 0, x - s.right) + abs(s.ground - y) * (0 if s.left <= x < s.right
                                                                          and s.area[1] <= y < s.area[3] else 1)
        i = min(range(len(self.strips)), key=far)
        s = self.strips[i]
        return self.starts[i] + max(0, min(x - s.left, s.right - s.left - 1))
