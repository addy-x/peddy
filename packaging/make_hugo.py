"""Hugo's in-between drawings, from its finished sheet peddy/frames/run-Hugo.png, which stays as it is.

  python packaging/make_hugo.py        (needs numpy, which the app itself does not)

run-Hugo-moves.png   one round of walking, made from the standing drawing: the legs swing, the arms and the body sway
run-Hugo-shows.png   the tricks, each from standing through its 16 drawings back to standing, with drawings between them
"""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image

FRAMES = Path(__file__).resolve().parent.parent / "peddy" / "frames"
CELL, GROUND = 340, 300
STEPS = 24           # drawings in one round of walking
WAY = (0, 0.18, 0.36, 0.8)   # how far each drawing is on its way from one of a trick to the next
BETWEEN = len(WAY)
SMALL = 170          # size of a drawing in the sheet of the tricks: enough for a taskbar at 200 %
SPLIT = 168          # between the legs
HIP = 252


def read(img: Image.Image) -> np.ndarray:
    """Colours times alpha, 0 to 1."""
    return np.asarray(img.convert("RGBA").convert("RGBa"), dtype=np.float32) / 255


def image(a: np.ndarray) -> Image.Image:
    return Image.fromarray((np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8), "RGBa").convert("RGBA")


def sample(a: np.ndarray, x: np.ndarray, y: np.ndarray) -> np.ndarray:
    """The picture at these places, between its pixels."""
    h, w = a.shape[:2]
    x, y = np.clip(x, 0, w - 1.001), np.clip(y, 0, h - 1.001)
    i, j = x.astype(int), y.astype(int)
    u, v = (x - i), (y - j)
    if a.ndim == 3:
        u, v = u[..., None], v[..., None]
    return (a[j, i] * (1 - u) + a[j, i + 1] * u) * (1 - v) + (a[j + 1, i] * (1 - u) + a[j + 1, i + 1] * u) * v


def over(top: np.ndarray, below: np.ndarray) -> np.ndarray:
    return top + below * (1 - top[..., 3:])


def rise(v, a, b):
    t = np.clip((v - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


# ---- walking

def walk(stand: np.ndarray, phase: float) -> np.ndarray:
    """At 0 and a half one foot passes the other, as when it stands."""
    turn = 2 * np.pi * phase
    y, x = np.mgrid[0:CELL, 0:CELL].astype(np.float32)

    def leg(near: bool) -> np.ndarray:
        swing = np.sin(turn) * (1 if near else -1)                 # forward is to the right
        up = max(0.0, np.cos(turn) * (1 if near else -1))          # lifted while it swings forward
        part = stand * ((x < SPLIT if near else x >= SPLIT) & (y > HIP - 6))[..., None]
        down = np.clip((y - HIP) / (GROUND - HIP), 0, 1.1)
        return sample(part, x - 23 * swing * down, y + 10 * up * down)

    belly = HIP + 20 * np.sqrt(np.clip(1 - ((x - SPLIT) / 47) ** 2, 0, 1))      # round at the bottom, so the legs come out of it
    body = stand * (1 - rise(y, belly - 3, belly + 1))[..., None]
    between = np.repeat(stand[:, SPLIT:SPLIT + 1], CELL, axis=1) * ((y > HIP) & (y <= 279) & (np.abs(x - SPLIT) < 20))[..., None]
    out = over(leg(True), over(body, over(leg(False), between)))
    # the whole body above the feet: a waddle from side to side, a nod, and the arms against the legs
    free = 1 - rise(y, 235, 285)
    roll = np.radians(2.6) * np.sin(turn)
    bob = 3.0 * np.abs(np.cos(turn)) ** 1.5 - 1.0
    head = 1 - rise(y, 165, 200)
    left = rise(-x, -132, -116) * rise(y, 185, 215) * (1 - rise(y, 256, 263))
    right = rise(x, 211, 221) * rise(y, 190, 215) * (1 - rise(y, 249, 256))
    reach = np.clip((y - 180) / 75, 0, 1)
    dx = roll * (GROUND - 40 - y) * free + head * 1.6 * np.sin(turn - 0.7) - 7 * np.sin(turn) * reach * left + 6 * np.sin(turn) * reach * right
    dy = -bob * free + head * 1.2 * np.cos(2 * turn - 0.8) - 3 * np.abs(np.sin(turn)) * reach * (left + right)
    return sample(out, x - dx, y - dy)


# ---- from one drawing of a trick to the next

def blurred(a: np.ndarray, times: int = 1) -> np.ndarray:
    for _ in range(times):
        for axis in (0, 1):
            p = np.pad(a, [(2, 2) if k == axis else (0, 0) for k in range(a.ndim)], mode="edge")
            n = a.shape[axis]
            a = sum(c * np.take(p, range(k, k + n), axis) for k, c in enumerate((1 / 16, 4 / 16, 6 / 16, 4 / 16, 1 / 16)))
    return a


def resized(a: np.ndarray, side: int) -> np.ndarray:
    y, x = (np.mgrid[0:side, 0:side].astype(np.float32) + 0.5) * a.shape[0] / side - 0.5
    return sample(a, x, y)


def flow(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """How far each place of `a` moves to look like `b`, found from coarse to fine."""
    layers = [(a, b)]
    while layers[-1][0].shape[0] > 14:
        layers.append(tuple(resized(blurred(p), p.shape[0] // 2) for p in layers[-1]))
    f = np.zeros((*layers[-1][0].shape[:2], 2), np.float32)
    for p, q in reversed(layers):
        n = p.shape[0]
        if f.shape[0] != n:
            f = resized(f, n) * (n / f.shape[0])
        y, x = np.mgrid[0:n, 0:n].astype(np.float32)
        for _ in range(4):
            moved = sample(q, x + f[..., 0], y + f[..., 1])
            gy, gx = np.gradient((moved + p) / 2, axis=(0, 1))
            diff = moved - p
            xx, yy, xy = (gx * gx).sum(-1), (gy * gy).sum(-1), (gx * gy).sum(-1)
            xt, yt = (gx * diff).sum(-1), (gy * diff).sum(-1)
            stiff, base, g = 0.02, f, f
            for _ in range(25):
                mean = blurred(g)
                rx, ry = xt + xx * (mean[..., 0] - base[..., 0]) + xy * (mean[..., 1] - base[..., 1]), \
                    yt + xy * (mean[..., 0] - base[..., 0]) + yy * (mean[..., 1] - base[..., 1])
                det = (xx + stiff) * (yy + stiff) - xy * xy
                g = mean - np.stack([((yy + stiff) * rx - xy * ry) / det, ((xx + stiff) * ry - xy * rx) / det], -1)
            f = base + np.clip(g - base, -2, 2)
    return f


def between(pair: tuple[np.ndarray, np.ndarray]) -> list[np.ndarray]:
    """`a` and the drawings after it, up to but without `b`."""
    a, b = pair
    if np.abs(a - b).mean() < 0.004:
        return [a] * BETWEEN
    there, back = flow(a, b), flow(b, a)
    y, x = np.mgrid[0:SMALL, 0:SMALL].astype(np.float32)
    out = [a]
    for t in WAY[1:]:       # either the one bent or the other: both at once would be seen double
        out.append(sample(a, x - t * there[..., 0], y - t * there[..., 1]) if t < 0.5 else
                   sample(b, x - (1 - t) * back[..., 0], y - (1 - t) * back[..., 1]))
    return out


def main() -> None:
    sheet = Image.open(FRAMES / "run-Hugo.png").convert("RGBA")
    cell = lambda n, row: sheet.crop((n * CELL, row * CELL, (n + 1) * CELL, (row + 1) * CELL))
    stand = cell(12, 0)
    moves = Image.new("RGBA", (STEPS * CELL, CELL))
    for n in range(STEPS):
        moves.paste(image(walk(read(stand), n / STEPS)), (n * CELL, 0))
    save(moves, "moves")
    small = lambda c: read(c.resize((SMALL, SMALL), Image.LANCZOS))
    rows = [[small(c) for c in (stand, *(cell(n, r) for n in range(16)), stand)] for r in range(1, sheet.height // CELL)]
    pairs = [p for row in rows for p in zip(row, row[1:])]
    with ProcessPoolExecutor(4) as pool:
        done = list(pool.map(between, pairs))
    wide = len(rows[0]) - 1
    shows = Image.new("RGBA", (wide * BETWEEN * SMALL, len(rows) * SMALL))
    for n, drawings in enumerate(done):
        for k, a in enumerate(drawings):
            shows.paste(image(a), ((n % wide * BETWEEN + k) * SMALL, n // wide * SMALL))
    save(shows, "shows")


def save(img: Image.Image, name: str) -> None:
    img.quantize(255, method=Image.Quantize.FASTOCTREE).save(FRAMES / f"run-Hugo-{name}.png", optimize=True)
    print(name, img.size)


if __name__ == "__main__":
    main()
