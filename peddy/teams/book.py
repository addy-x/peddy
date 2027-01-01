"""이모티콘 메뉴가 기억하는 것. 즐겨찾기, 최근, 순서, 고정, 크기, 시작 화면은 ~/.peddy/teams.json에만 쓴다.

Peddy의 설정(~/.peddy/settings.json)은 지금 쓰는 캐릭터를 알려고 읽기만 한다. 거기서 이 기능을 껐는지도 본다.
무늬(Inky의 고등어, 치즈)도 캐릭터 하나처럼 다룬다. 이름은 Inky-mackerel, Inky-cheese이다.
이모티콘은 peddy/emoticons/<캐릭터 이름>/*.webp이고 순서는 파일 이름순이다. 만드는 법은 packaging/make_emoticons.py에 있다.
글자 없는 그림은 그 안의 notext 폴더에 같은 파일 이름으로 둔다.
"""
from __future__ import annotations

from pathlib import Path

from .. import store

FAVORITES, RECENT = "*favorites", "*recent"     # 캐릭터 이름이 될 수 없는 글자로 시작한다
SIZES = {"작게": 120, "보통": 160, "크게": 200}
SWITCH = "teams"        # Peddy의 설정에서 이 기능의 이름
FIRST = "Manto"     # 메인에 그림이 없을 때
MOST_RECENT = 24
TYPE = ".webp"


def point(v: object) -> bool:
    return isinstance(v, list) and len(v) == 2 and all(type(n) in (int, float) for n in v)


def carry_over(old: Path, new: Path) -> None:
    """시험판에서 쓰던 즐겨찾기, 순서, 고정을 처음 한 번 이어받는다. 시험판의 파일은 그대로 둔다."""
    if not new.exists() and (data := store.read_json(old)):
        store.write_json(new, data)


def strings(v: object) -> list[str]:
    return list(dict.fromkeys(s for s in v if isinstance(s, str))) if isinstance(v, list) else []


def arranged(there: list[str], order: list[str]) -> list[str]:
    """정해 둔 순서대로. 새로 생긴 것은 뒤에 붙는다."""
    have = set(there)
    kept = [n for n in order if n in have]
    done = set(kept)
    return kept + [n for n in there if n not in done]


class Book:
    def __init__(self, file: Path, peddy: Path, names: list[str], folder: Path, old: dict[str, str] | None = None,
                 coats: dict[str, dict[str, str]] | None = None) -> None:
        """coats: {캐릭터: {Peddy 설정에 적히는 무늬 이름: 여기서 쓰는 이름}}"""
        self.file, self.peddy, self.folder, self.old, self.coats = file, peddy, folder, old or {}, coats or {}
        self.kin = {n: [pet, *ones.values()] for pet, ones in self.coats.items() for n in (pet, *ones.values())}     # 무늬만 다른 것들
        self.names = [n for name in names for n in self.kin.get(name, [name])]
        data = store.read_json(file)
        moved = data.get("moved")
        self.moved: dict[str, list[float]] = {k: v for k, v in moved.items() if point(v)} if isinstance(moved, dict) else {}
        self.favorites, self.recent = strings(data.get("favorites")), strings(data.get("recent"))
        self.order = strings(data.get("order"))         # 캐릭터 순서. 직접 옮긴 적이 없으면 비어 있다
        # 이모티콘의 순서와 고정. 캐릭터마다, 즐겨찾기도 따로: {화면: 이름들}
        self.sorted, self.fixed = ({k: strings(v) for k, v in d.items()} if isinstance(d := data.get(key), dict) else {}
                                   for key in ("sorted", "fixed"))
        self.size = data.get("size") if data.get("size") in SIZES.values() else SIZES["보통"]
        self.home = data.get("home") if isinstance(data.get("home"), str) else None
        self.text = data.get("text") is not False       # 글자 있는 그림을 보일지
        self.plain: set[str] = set()        # 글자 없는 그림도 있는 것
        self.pictures: dict[str, list[str]] = {}
        self._seen: tuple | None = None
        self._main = FIRST
        self.on = True      # Peddy의 메뉴에서 끄면 False
        self.scan()
        if self.order and data.get("version") != 2:     # 예전에는 메인이 늘 맨 위였다. 그때 보이던 대로 옮겨 온다
            main = self.main()
            self.order = [main] + [n for n in self._ordered() if n != main]
            self.save()

    def save(self) -> None:
        store.write_json(self.file, {"version": 2, "moved": self.moved, "favorites": self.favorites, "recent": self.recent,
                                     "order": self.order, "sorted": self.sorted, "fixed": self.fixed,
                                     "size": self.size, "text": self.text, "home": self.home})

    # ---- 그림 ----

    def scan(self) -> None:
        """폴더에 있는 그림들. 이름은 '캐릭터/파일 이름'이다."""
        self.pictures, self.plain = {}, set()
        for name in self.names:
            try:
                found = sorted(f.stem for f in (self.folder / name).iterdir() if f.suffix.lower() == TYPE)
            except OSError:
                continue
            if found:
                self.pictures[name] = [f"{name}/{stem}" for stem in found]
                self.plain |= {one for one in self.pictures[name] if (self.folder / name / "notext" / f"{one.split('/')[1]}{TYPE}").is_file()}

    def path(self, one: str) -> Path:
        name, stem = one.split("/")
        return self.folder / name / ("notext" if self.bare(one) else "") / f"{stem}{TYPE}"

    def bare(self, one: str) -> bool:
        """글자 없는 그림으로 보일지. 그 그림이 없으면 글자 있는 것으로."""
        return not self.text and one in self.plain

    def shown(self, view: str) -> list[str]:
        if view not in (FAVORITES, RECENT):
            return list(self.pictures.get(view, ()))
        there = {one for ones in self.pictures.values() for one in ones}
        return [one for one in (self.favorites if view == FAVORITES else self.recent) if one in there]

    def listed(self, view: str) -> list[str]:
        """메뉴에 나오는 순서: 고정한 것, 그다음 나머지. 최근 쓴 것은 쓴 순서 그대로."""
        there = self.shown(view)
        if view == RECENT:
            return there
        first = self.pins(view)
        return first + [one for one in arranged(there, self.sorted.get(view, [])) if one not in first]

    def pins(self, view: str) -> list[str]:
        there = set(self.shown(view))
        return [one for one in self.fixed.get(view, []) if one in there]

    def pin(self, view: str, one: str) -> None:
        """맨 앞에 고정하거나 푼다. 풀면 원래 있던 자리로 돌아간다."""
        now = self.pins(view)
        self.fixed[view] = [n for n in now if n != one] if one in now else [one, *now]
        self.save()

    def place(self, view: str, one: str, to: int) -> None:
        """to번째로 옮긴다. 고정한 것은 고정한 것끼리, 나머지는 나머지끼리."""
        first, items = self.pins(view), self.listed(view)
        if view == RECENT or one not in items:
            return
        group = first if one in first else items[len(first):]
        now = [n for n in group if n != one]
        now.insert(max(0, min(to - (0 if one in first else len(first)), len(now))), one)
        if now == group:
            return
        if one in first:
            self.fixed[view] = now
        else:       # 고정한 것이 풀리면 돌아갈 자리는 남겨 둔다
            rest = iter(now)
            self.sorted[view] = [n if n in first else next(rest) for n in arranged(self.shown(view), self.sorted.get(view, []))]
        self.save()

    # ---- 캐릭터 ----

    def main(self) -> str:
        """지금 Peddy에서 쓰는 캐릭터. 파일이 바뀌었을 때만 다시 읽는다."""
        try:
            s = self.peddy.stat()
            now = s.st_mtime_ns, s.st_size
            if now != self._seen:
                data = store.parse(self.peddy)
                self.on = data.get(SWITCH, True) is not False
                name = data.get("pet")
                name = self.old.get(name, name) if isinstance(name, str) else None
                name = name if name in self.names else FIRST
                colour = data.get("colour")
                self._main, self._seen = self.coats.get(name, {}).get(colour, name) if isinstance(colour, str) else name, now
        except (OSError, ValueError):
            pass    # 없거나 쓰는 중이면 알던 대로
        return self._main

    def side(self) -> list[str]:
        """메뉴에 나오는 순서. 직접 옮긴 적이 없으면 메인이 맨 위다."""
        if self.order:
            return self._ordered()
        main = self.main()
        top = [main] + [n for n in self.kin.get(main, ()) if n != main]
        return top + [n for n in self.names if n not in top]

    def _ordered(self) -> list[str]:
        """정해 둔 순서대로. 그 뒤에 생긴 무늬는 원래 캐릭터 바로 아래에, 다른 새 캐릭터는 맨 끝에."""
        now = arranged(self.names, self.order)
        for pet, ones in self.coats.items():
            new = [n for n in ones.values() if n in now and n not in self.order]
            now = [n for n in now if n not in new]
            if pet in now:
                now[now.index(pet) + 1:now.index(pet) + 1] = new
        return now

    def title(self, name: str) -> str:
        """화면에 보이는 이름."""
        return next((f"{pet} {colour}" for pet, ones in self.coats.items() for colour, n in ones.items() if n == name), name)

    def move(self, name: str, to: int) -> None:
        now = self.side()
        if name in now:
            rest = [n for n in now if n != name]
            rest.insert(max(0, min(to, len(rest))), name)
            if rest != now:
                self.order = rest
                self.save()

    def with_pictures(self) -> str:
        """메인. 그림이 없으면 Manto."""
        main = self.main()
        return main if main in self.pictures else FIRST

    def start(self) -> str:
        return self.home if self.home in (FAVORITES, RECENT, *self.names) else self.with_pictures()

    # ---- 고른 것 ----

    def star(self, one: str) -> None:
        if one in self.favorites:
            self.favorites.remove(one)
            for kept in (self.sorted, self.fixed):
                kept[FAVORITES] = [n for n in kept.get(FAVORITES, []) if n != one]
        else:
            self.favorites.append(one)
        self.save()

    def used(self, one: str) -> None:
        self.recent = [one, *(r for r in self.recent if r != one)][:MOST_RECENT]
        self.save()

    def resize(self, size: int) -> None:
        self.size = size
        self.save()

    def write(self) -> None:
        """글자를 켜거나 끈다."""
        self.text = not self.text
        self.save()

    def go_home(self, view: str) -> None:
        """시작 화면으로 고정하거나, 이미 그러면 푼다."""
        self.home = None if self.home == view else view
        self.save()
