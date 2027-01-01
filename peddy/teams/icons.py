"""메뉴의 아이콘. 선 굵기가 고르고 끝과 모서리가 둥글다. 24×24 눈금에 직접 그린 것이라 가져온 그림은 없다."""
from __future__ import annotations

import math
from functools import lru_cache

from PIL import Image, ImageChops, ImageDraw

FINE = 8        # 이만큼 크게 그려 줄인다


def _star(out: float = 9.6, deep: float = .46) -> list[tuple[float, float]]:
    at = ((-math.pi / 2 + i * math.pi / 5, out if i % 2 == 0 else out * deep) for i in range(10))
    return [(12 + r * math.cos(a), 12.7 + r * math.sin(a)) for a, r in at]


def _turned(points: list[tuple[float, float]], by: float) -> list[tuple[float, float]]:
    c, s = math.cos(by), math.sin(by)
    return [(12 + (x - 12) * c - (y - 12) * s, 12 + (x - 12) * s + (y - 12) * c) for x, y in points]


PIN = [(8.2, 2.6), (15.8, 2.6), (15.0, 4.9), (15.0, 9.3), (17.9, 13.6), (6.1, 13.6), (9.0, 9.3), (9.0, 4.9)]
HOUSE = [(12, 3.6), (20.6, 11.2), (18.2, 11.2), (18.2, 19.8), (5.8, 19.8), (5.8, 11.2), (3.4, 11.2)]
# 이름 -> (속을 채울지, [(점들, 닫힌 모양인지)], 선 굵기)
SHAPES: dict[str, tuple[bool, list, float]] = {
    "star": (False, [(_star(), True)], 1.7), "starred": (True, [(_star(), True)], 1.7),
    "clock": (False, [([(12, 7.2), (12, 12.4), (15.6, 14.4)], False)], 1.7),
    "pin": (False, [(_turned(PIN, math.pi / 4), True), (_turned([(12, 13.6), (12, 21.6)], math.pi / 4), False)], 1.7),
    "pinned": (True, [(_turned(PIN, math.pi / 4), True), (_turned([(12, 13.6), (12, 21.6)], math.pi / 4), False)], 1.7),
    "home": (True, [(HOUSE, True)], 2.0),
    "up": (False, [([(5.5, 15), (12, 8.8), (18.5, 15)], False)], 2.6), "down": (False, [([(5.5, 9), (12, 15.2), (18.5, 9)], False)], 2.6)}


@lru_cache(maxsize=256)
def icon(name: str, px: int, colour: str, edge: str | None = None) -> Image.Image:
    """한 변이 px인 그림. edge를 주면 colour로 채우고 둘레는 edge로 그린다."""
    k = px * FINE / 24
    filled, parts, wide = SHAPES[name]
    line, full = (Image.new("L", (px * FINE,) * 2) for _ in range(2))
    d, f = ImageDraw.Draw(line), ImageDraw.Draw(full)
    r = wide * k / 2
    for points, closed in parts:
        points = [(x * k, y * k) for x, y in points]
        if closed and filled:
            f.polygon(points, 255)
        for a, b in zip(points, points[1:] + points[:1] if closed else points[1:]):
            d.line((a, b), 255, round(2 * r))
        for x, y in points:
            d.ellipse((x - r, y - r, x + r, y + r), 255)
    if name == "clock":
        d.ellipse((2.6 * k, 2.6 * k, 21.4 * k, 21.4 * k), None, 255, round(2 * r))
    out = Image.new("RGBA", (px, px), colour)
    small = [m.resize((px, px), Image.LANCZOS) for m in (line, full)]
    if not edge:
        out.putalpha(ImageChops.lighter(*small) if filled else small[0])
        return out
    out.putalpha(ImageChops.lighter(*small))
    top = Image.new("RGBA", (px, px), edge)
    top.putalpha(small[0])
    out.alpha_composite(top)
    return out
