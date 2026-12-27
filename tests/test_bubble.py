import json
import tkinter as tk
from types import SimpleNamespace

from peddy.app import fonts
from peddy import bubble as bubbles
from peddy.bubble import BUBBLE_MS, FULL_MS, NEWS_MS, Bubble, ink
from peddy.ring import bar, ring
from peddy.sources import Item
from peddy.sources.claude_code import CLAUDE, answer
from peddy.installer import NOT_SURE, Job
from peddy.theme import DARK, LIGHT
from peddy.updates import APPS, Notice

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


def test_a_bubble_with_the_quotas_the_time_or_an_answer(monkeypatch):
    said = answer(json.dumps({"type": "assistant", "cwd": "D:/x/demo", "message": {"content": [
        {"type": "text", "text": "Done.\n\n| a | b |\n|--|--|\n| 1 | 2 |"}]}}).encode())
    assert (said.opens, said.gauge) == (CLAUDE, None) and "1\t2" in said.full
    clock = Item("Now", ("noon",))
    items = [Item("Gemini", ("80 %",), 0.8, gauge=(0.8, 0.9)), Item("Claude", ("-",), gauge=(None, None))]
    root = tk.Tk()   # one for both: a second one in the same process sometimes does not start
    try:
        root.withdraw()
        app = SimpleNamespace(root=root, px=round, theme=DARK, font_b=("Segoe UI", 9, "bold"), font_s=("Segoe UI", 8),
                              items=items, told=lambda: items, last_answer=lambda: said, notices=lambda: [], working=lambda: False)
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
        new_versions(root, app, monkeypatch)
    finally:
        if "after" in vars(tk.Toplevel):
            del tk.Toplevel.after
        root.destroy()


def new_versions(root, app, monkeypatch):
    """Above the quotas or the time, on any screen and theme, and what the buttons do."""
    opened, put_off, waits, after = [], [], [], tk.Toplevel.after
    monkeypatch.setattr(bubbles, "start", opened.append)
    monkeypatch.setattr(tk.Toplevel, "after", lambda self, ms, *a: waits.append(ms) or after(self, ms, *a), raising=False)
    owner = lambda: SimpleNamespace(app=app, x=800, head=1500, figure=SimpleNamespace(height=42, hat=0), area=(0, 0, 2400, 1600), bubble=None)
    quotas, clock, app.last_answer = app.items, [Item("Now", ("noon",))], lambda: None
    every = [Notice(a, "10.10.10", "10.10.9", bool(a.setup)) for a in APPS]
    jobs, updated, stopped = {}, [], []
    app.job, app.update, app.stop_update = lambda a: jobs.get(a.name), updated.append, stopped.append
    label = lambda b, n: next(b.cv.itemcget(i, "text") for i in b.cv.find_withtag(f"button{n}") if b.cv.type(i) == "text")
    find = lambda b, word, nth=0: [n for n in range(len(b.buttons)) if label(b, n) == word][nth]
    app.later = lambda: (put_off.append(1), found.clear())[1]
    app.notices = lambda: found
    texts = lambda b: [b.cv.itemcget(i, "text") for i in b.cv.find_all() if b.cv.type(i) == "text"]
    over = lambda a, b: a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]
    def press(b, n):
        b.acted = -1.0, 0, 0          # some time after the last one
        click(b, n)
    click = lambda b, n: b.press(SimpleNamespace(x=(b.buttons[n][0][0] + b.buttons[n][0][2]) // 2, y=(b.buttons[n][0][1] + b.buttons[n][0][3]) // 2))
    for scale in (1, 1.25, 1.5, 2):
        root.tk.call("tk", "scaling", scale * 96 / 72)
        app.px, (app.font_b, app.font_s) = lambda v, s=scale: round(v * s), fonts(root)
        for theme in (LIGHT, DARK):
            for items in (quotas, clock):
                for found, jobs in (([every[2]], {}), ([every[3]], {}), (every[1:3], {}), (list(every), {}),
                                    ([every[1]], {"AI Battery": Job(APPS[1], "load", 0.4)}), ([every[0]], {"Peddy": Job(APPS[0], "install", 1)}),
                                    ([every[2]], {"Memos": Job(APPS[2], "open")}), ([every[2]], {"Memos": Job(APPS[2], "install", 1)}),
                                    ([every[1]], {"AI Battery": Job(APPS[1], "failed", why=NOT_SURE)}),
                                    (list(every), {"Peddy": Job(APPS[0], "wait"), "AI Battery": Job(APPS[1], "load", 1), "Memos": Job(APPS[2], "open")}),
                                    (list(every), {"AI Battery": Job(APPS[1], "failed", why=NOT_SURE), "Memos": Job(APPS[2], "install", 1)})):
                    app.theme, app.items, app.told = theme, items, lambda: app.items
                    b = Bubble(owner())
                    root.update()
                    cv, said = b.cv, texts(b)
                    many = len(found) > 1
                    going = [j for j in jobs.values() if j.active]
                    still = [n for n in found if n.app.name not in [j.app.name for j in going]]
                    assert said.count("다운로드") == len(still) and said.count("업데이트") == sum(n.can for n in still)
                    assert said.count("취소") == sum(j.phase != "install" for j in going) and said.count("다음에") == (many or not going)
                    assert len(b.buttons) == sum(map(said.count, ("다운로드", "업데이트", "취소", "다음에")))
                    assert all(any(j.text in s for s in said) for j in jobs.values())
                    assert all(any(n.app.name in s for s in said) for n in found)
                    boxes = [cv.bbox(i) for i in cv.find_all() if cv.type(i) == "text"]
                    assert all(0 <= x[0] and x[2] <= cv.winfo_width() and x[3] <= cv.winfo_height() for x in boxes)
                    assert not [1 for n, x in enumerate(boxes) for y in boxes[n + 1:] if over(x, y)], (scale, found, jobs)
                    places = [place for place, _ in b.buttons]
                    assert not [1 for n, x in enumerate(places) for y in places[n + 1:] if over(x, y)]
                    assert all(place[2] <= cv.winfo_width() for place in places)
                    for place, _ in b.buttons:       # each with its own word, and that inside
                        inside = [x for x in boxes if over(x, place)]
                        assert len(inside) == 1 and place[0] < inside[0][0] and inside[0][2] < place[2], (scale, found, jobs)
                    title = next(y for y, s in zip(boxes, said) if s in ("Gemini", "Now"))
                    assert all(place[3] < title[1] for place, _ in b.buttons)
                    b.close()
    assert set(waits) == {NEWS_MS, BUBBLE_MS} and NEWS_MS > BUBBLE_MS      # the shorter one without a button in it
    # one app: the page closes the bubble, an update stays in it, and "다음에" leaves what is under it
    found, jobs = [every[2]], {}
    b = Bubble(owner())
    press(b, find(b, "다운로드"))
    assert opened == [APPS[2].page] and updated == [] and not b.top.winfo_exists()
    b = Bubble(owner())
    press(b, find(b, "업데이트"))
    assert updated == [APPS[2]] and b.top.winfo_exists() and len(opened) == 1
    jobs = {"Memos": Job(APPS[2], "wait")}
    b.paint()
    b.press(SimpleNamespace(x=b.acted[1] + 1, y=b.acted[2]))        # the second press of a double click
    assert stopped == [] and b.top.winfo_exists()
    app.working = lambda: True
    b.expire()
    assert b.top.winfo_exists()
    app.working = lambda: False
    b.expire()
    assert not b.top.winfo_exists()
    jobs = {"Memos": Job(APPS[2], "load", 0.5)}
    b = Bubble(owner())
    press(b, find(b, "취소"))
    assert stopped == [APPS[2]]
    b.close()
    jobs = {}
    b = Bubble(owner())
    press(b, find(b, "다음에"))
    assert put_off == [1] and b.top.winfo_exists() and texts(b) == ["Now", "noon"] and not b.buttons
    b.acted = -1.0, 0, 0
    b.press(SimpleNamespace(x=5, y=5))
    assert not b.top.winfo_exists()
    # several: one after the other
    found = every[:2]
    b = Bubble(owner())
    press(b, find(b, "다운로드")), press(b, find(b, "다운로드", 1))
    assert opened[1:] == [APPS[0].page, APPS[1].page] and b.top.winfo_exists()
    press(b, find(b, "업데이트", 1))
    assert updated[1:] == [APPS[1]]
    b.close()
    # with Claude's answer there is no room for them
    app.last_answer = lambda: Item("Claude", ("Done.",), full="Done.")
    b = Bubble(owner(), True)
    assert not b.buttons and "다운로드" not in texts(b)
    b.close()
    app.items = quotas
