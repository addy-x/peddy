from peddy.bubble import ink
from peddy.ring import bar, ring
from peddy.theme import DARK

RED, BLUE = "#ff0000", "#0000ff"


def red(img, points):
    return sum(img.getpixel(at)[0] > 128 for at in points)


def test_the_bar_fills_from_the_bottom():
    column = [(2, y) for y in range(100)]
    assert red(bar(4, 100, 0, RED, BLUE, "#000000"), column) == red(bar(4, 100, None, RED, BLUE, "#000000"), column) == 0
    half = bar(4, 100, 0.5, RED, BLUE, "#000000")
    assert abs(red(half, column) - 50) <= 2 and half.getpixel((2, 90))[0] > 128


def test_the_ring_fills_clockwise_from_the_top():
    right, left = (61, 32), (2, 32)
    assert [red(ring(64, 8, v, RED, BLUE, "#000000"), [right, left]) for v in (0, 0.5, 1)] == [0, 1, 2]
    assert red(ring(64, 8, 0.5, RED, BLUE, "#000000"), [right]) == 1


def test_a_gauge_warns_like_ai_battery():
    assert [ink(left, "own", DARK) for left in (0.31, 0.3, 0.11, 0.1, 0)] == ["own", DARK.warn, DARK.warn, DARK.low, DARK.low]
