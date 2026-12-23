import pytest

from peddy import theme
from peddy.sources.ai_battery import QUOTAS
from peddy.sources.base import Item


def lum(h):
    v = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    r, g, b = (c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in v)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a, b):
    hi, lo = sorted((lum(a), lum(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


@pytest.mark.parametrize("t", [theme.LIGHT, theme.DARK], ids=["light", "dark"])
def test_the_bubble_is_readable(t):
    titles = [colour[t.dark] for _, colour in QUOTAS.values()] + [Item("", ()).colour[t.dark]]
    assert min(contrast(c, t.bg) for c in (*titles, t.text, t.low)) >= 4.5
