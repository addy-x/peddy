"""The emoticon button in Teams: its pictures, its settings and how Peddy starts it. The button itself only runs on Windows."""
import json
import os
from pathlib import Path
from types import SimpleNamespace

import pytest
from PIL import Image

from peddy import art, teams
from peddy.teams.book import Book, carry_over

PICTURES = Path(teams.__file__).parent.parent / "emoticons"
FOLDERS = sorted(p.name for p in PICTURES.iterdir())


def test_every_pet_and_coat_has_its_emoticons():
    pets = art.catalog((art.BUILT_IN,))
    assert set(FOLDERS) == {*pets, *(f"{n}-{end}" for n, ends in art.COATS.items() for end in ends.values())}


@pytest.mark.parametrize("name", FOLDERS)
def test_the_pictures_come_with_and_without_words(name):
    words, bare = ({f.name for f in folder.iterdir() if f.is_file()} for folder in (PICTURES / name, PICTURES / name / "notext"))
    assert words == bare and len(words) == 45 and {f[-5:] for f in words} == {".webp"}
    for f in (PICTURES / name).rglob("*.webp"):
        with Image.open(f) as img:
            assert max(img.size) == 240 and img.mode == "RGBA" and f.stat().st_size < 40_000


def test_they_do_not_make_the_installer_much_larger():
    assert sum(f.stat().st_size for f in PICTURES.rglob("*.webp")) < 30e6       # they cannot be compressed further


def book(at: Path, **settings) -> Book:
    (at / "peddy.json").write_text(json.dumps(settings), "utf-8")
    return Book(at / "teams.json", at / "peddy.json", ["Manto", "Coco"], PICTURES)


def test_what_the_trial_kept_is_taken_over_once(tmp_path):
    old, new = tmp_path / "trial.json", tmp_path / "teams.json"
    carry_over(old, new)
    assert not new.exists()             # there was no trial
    old.write_text(json.dumps({"version": 2, "favorites": ["Coco/01_넵"], "order": ["Coco", "Manto"], "size": 200, "text": False,
                               "fixed": {"Manto": ["Manto/16_화이팅"]}, "moved": {"icon": [-40, -14], "corner": "?"}}), "utf-8")
    carry_over(old, new)
    b = book(tmp_path, pet="Manto")
    assert b.favorites == ["Coco/01_넵"] and b.side() == ["Coco", "Manto"] and b.size == 200 and not b.text
    assert b.listed("Manto")[0] == "Manto/16_화이팅" and b.moved == {"icon": [-40, -14]} and b.path("Coco/01_넵").parent.name == "notext"
    b.star("Coco/01_넵")
    carry_over(old, new)                # what was changed since stays
    assert book(tmp_path).favorites == [] and json.loads(old.read_text("utf-8"))["favorites"]


def test_it_sees_that_it_was_switched_off_and_which_pet_is_used(tmp_path):
    b = book(tmp_path)
    assert b.main() == "Manto" and b.on
    for settings, main, on in (({"pet": "Coco", "teams": False}, "Coco", False), ({"pet": "Coco", "teams": True, "a": 1}, "Coco", True)):
        (tmp_path / "peddy.json").write_text(json.dumps(settings), "utf-8")
        assert (b.main(), b.on) == (main, on)
    (tmp_path / "peddy.json").write_text("{", "utf-8")      # being written
    assert b.main() == "Coco" and b.on


def test_it_runs_while_teams_is_there_and_rests_after_an_error():
    now, started, seen = [0.0], [], [False]
    k = teams.Keeper(lambda: started.append(SimpleNamespace(code=None, poll=lambda: started[-1].code)) or started[-1],
                     lambda: seen[0], lambda: now[0])
    k.tick(True)
    assert not started                  # no Teams: nothing runs
    seen[0] = True
    k.tick(False)
    assert not started                  # switched off
    k.tick(True), k.tick(True)
    assert len(started) == 1
    started[-1].code = 0                # Teams was closed, or it was switched off and on again
    k.tick(True)
    assert len(started) == 2
    for wait in teams.AGAIN_S[:3]:
        started[-1].code, n = 1, len(started)
        k.tick(True)
        now[0] += wait - 1
        k.tick(True)
        assert len(started) == n
        now[0] += 1
        k.tick(True)
        assert len(started) == n + 1
    now[0] += teams.FINE_S + 1          # it ran well for long
    started[-1].code = 1
    k.tick(True)
    assert k.errors == 1


def test_a_button_that_cannot_start_does_not_stop_peddy():
    def broken():
        raise OSError("not allowed")
    k = teams.Keeper(broken, lambda: True, lambda: 0.0)
    k.tick(True)
    assert k.child is None and k.again == teams.AGAIN_S[0]


def test_how_it_is_started(monkeypatch):
    monkeypatch.setattr(teams.sys, "frozen", True, raising=False)
    assert teams.command()[1:] == ["--teams", "--parent", str(os.getpid())]
    monkeypatch.delattr(teams.sys, "frozen")
    assert teams.command()[1:3] == ["-m", "peddy"] and "--teams" in teams.command()


def test_only_ctrl_v_is_ever_typed():
    """Nothing is sent: the source knows no other keys, and no click."""
    source = (Path(teams.__file__).parent / "paste.py").read_text("utf-8")
    assert source.count("SendInput(") == 1 and "((0x11, 0), (0x56, 0), (0x56, 2), (0x11, 2))" in source
    button = (Path(teams.__file__).parent / "button.py").read_text("utf-8")
    assert not any(name in button for name in ("SendInput", "keybd_event", "mouse_event", "PostMessage", "SendMessage"))
