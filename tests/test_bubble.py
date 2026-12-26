import json
import tkinter as tk
from types import SimpleNamespace

from peddy.app import fonts
from peddy.bubble import BUBBLE_MS, FULL_MS, Bubble, ink
from peddy.ring import bar, ring
from peddy.sources import Item
from peddy.sources.claude_code import CLAUDE, answer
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


def test_a_bubble_with_the_quotas_the_time_or_an_answer():
    said = answer(json.dumps({"type": "assistant", "cwd": "D:/x/demo", "message": {"content": [
        {"type": "text", "text": "Done.\n\n| a | b |\n|--|--|\n| 1 | 2 |"}]}}).encode())
    assert (said.opens, said.gauge) == (CLAUDE, None) and "1\t2" in said.full
    clock = Item("Now", ("noon",))
    items = [Item("Gemini", ("80 %",), 0.8, gauge=(0.8, 0.9)), Item("Claude", ("-",), gauge=(None, None))]
    root = tk.Tk()   # one for both: a second one in the same process sometimes does not start
    try:
        root.withdraw()
        app = SimpleNamespace(root=root, px=round, theme=DARK, font_b=("Segoe UI", 9, "bold"), font_s=("Segoe UI", 8),
                              items=items, told=lambda: items, last_answer=lambda: said)
        waits, after = [], tk.Misc.after
        tk.Toplevel.after = lambda self, ms, *a: waits.append(ms) or after(self, ms, *a)
        for full in (False, True):
            bubble = Bubble(SimpleNamespace(app=app, x=400, head=700, figure=SimpleNamespace(height=42, hat=0), area=(0, 0, 1200, 800), bubble=None), full)
            root.update()
            texts = [bubble.cv.itemcget(i, "text") for i in bubble.cv.find_all() if bubble.cv.type(i) == "text"]
            assert ("80" in texts and "Gemini" in texts) != full and ("Claude · demo" in texts) == full
            assert len(bubble.images) == (0 if full else 4)
            if full:   # the answers are switched off while it is open
                app.last_answer = lambda: None
                bubble.paint()
                assert len(bubble.images) == 4
            bubble.close()
        assert waits == [BUBBLE_MS, FULL_MS] == [8000, 90000]
        # without AI Battery and an answer: only the time, and no word about resting
        app.items, app.told = [clock], lambda: app.items
        bubble = Bubble(SimpleNamespace(app=app, x=400, head=700, figure=SimpleNamespace(height=42, hat=0), area=(0, 0, 1200, 800), bubble=None))
        assert [bubble.cv.itemcget(i, "text") for i in bubble.cv.find_all() if bubble.cv.type(i) == "text"] == ["Now", "noon"]
        assert not bubble.images
        bubble.close()
        # larger screens: no line of text on another one, or past the edge
        app.items = items
        for scale in (1, 1.25, 1.5, 2):
            root.tk.call("tk", "scaling", scale * 96 / 72)
            app.px, (app.font_b, app.font_s) = lambda v, s=scale: round(v * s), fonts(root)
            bubble = Bubble(SimpleNamespace(app=app, x=800, head=1500, figure=SimpleNamespace(height=42, hat=0), area=(0, 0, 2400, 1600), bubble=None))
            root.update()
            boxes = [bubble.cv.bbox(i) for i in bubble.cv.find_all() if bubble.cv.type(i) == "text"]
            assert all(b[2] <= bubble.cv.winfo_width() and b[3] <= bubble.cv.winfo_height() for b in boxes)
            assert not [(a, b) for n, a in enumerate(boxes) for b in boxes[n + 1:]
                        if a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]], scale
            bubble.close()
    finally:
        if "after" in vars(tk.Toplevel):
            del tk.Toplevel.after
        root.destroy()
