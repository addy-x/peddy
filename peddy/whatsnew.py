"""What the pet tells once after it has become a newer version. A click on it opens the notes of the release.

For a new version put its lines here: at most three, of about 17 letters each, since longer ones run through the card. A version
without lines, e.g. one that only mends something, just says that it is there.
"""
from __future__ import annotations

NEW = {"0.14.0": ("Teams 입력칸 옆에 이모티콘", "버튼이 생겼어요", "누르면 자세히 볼 수 있어요")}


def lines(version: str) -> tuple[str, ...]:
    return NEW.get(version, ())
