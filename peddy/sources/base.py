"""What a source gives the pet. The pet knows only this, not where it comes from."""
from __future__ import annotations

from dataclasses import KW_ONLY, dataclass
from typing import Protocol


@dataclass(frozen=True)
class Item:
    """One block in the bubble: a coloured title with lines under it."""
    title: str
    lines: tuple[str, ...]
    energy: float | None = None                       # 0 to 1: the lowest one of all sets the pet's pace; None = no say
    colour: tuple[str, str] = ("#55555a", "#aeaeb2")  # of the title, on the light and on the dark theme
    _: KW_ONLY
    opens: str = ""                                   # what a click on it starts, for os.startfile
    gauge: tuple[float | None, float | None] | None = None   # 0 to 1: what is left, as a ring and as a bar beside it
    mark: str = ""                                    # stands in the ring while it has no value, as a warning
    full: str = ""                                    # all of it, if `lines` is only the beginning


class Source(Protocol):
    name: str  # shown when it cannot be read

    def read(self) -> list[Item]:
        """Called every few seconds on the window's thread, so it must be quick: read a file, do not use the
        network. An empty list = nothing to say."""


class News(Protocol):
    name: str

    def news(self) -> list[Item]:
        """Also called every few seconds: what is new since the last call. The first call says nothing."""
