import pytest

from peddy import theme
from peddy.bubble import CLEAR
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
    assert min(contrast(c, t.bg) for c in (*titles, t.text, t.low, theme.NEW[t.dark])) >= 4.5     # a button is NEW with bg on it
    assert contrast(t.text, t.track) >= 4.5      # the other button


@pytest.mark.parametrize("t", [theme.LIGHT, theme.DARK], ids=["light", "dark"])
@pytest.mark.parametrize("behind", [0, 255], ids=["on black", "on white"])
def test_it_is_still_readable_with_what_is_behind_it_showing(t, behind):
    seen = lambda c: "#" + "".join(f"{round(int(c[i:i + 2], 16) * CLEAR + behind * (1 - CLEAR)):02x}" for i in (1, 3, 5))
    titles = [colour[t.dark] for _, colour in QUOTAS.values()] + [Item("", ()).colour[t.dark]]
    assert contrast(seen(t.text), seen(t.bg)) >= 7
    assert min(contrast(seen(c), seen(t.bg)) for c in (*titles, t.low, theme.NEW[t.dark])) >= 4      # bold, and one short line
