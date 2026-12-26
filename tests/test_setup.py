"""What Peddy-Setup.exe asks and unpacks. That it really installs can only be tried on Windows."""
import ctypes
import importlib.util
import sys
import zipfile
from pathlib import Path
from types import SimpleNamespace

import pytest

APP, OUTFIT = "_internal/peddy/frames/run-Pip.png", "_internal/peddy/frames/outfits/santa/run-Pip.png"


@pytest.fixture
def setup(monkeypatch, tmp_path):
    """run(*arguments, press=[...]) -> its exit code; .asked: the questions; .unpacked: the files it would install."""
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "local"))
    monkeypatch.setenv("SystemRoot", str(tmp_path / "windows"))
    spec = importlib.util.spec_from_file_location("setup_main", Path(__file__).parent.parent / "packaging" / "setup_main.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    with zipfile.ZipFile(tmp_path / "payload.zip", "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("Peddy.exe", b"x" * 2**20)
        z.writestr(APP, b"x" * 2**20)
        z.writestr("_internal/peddy/frames/outfits/", b"")
        z.writestr(OUTFIT, b"x" * 5 * 2**20)
    monkeypatch.setattr(module, "HERE", tmp_path)
    monkeypatch.setattr(ctypes, "windll", SimpleNamespace(kernel32=SimpleNamespace(SetDllDirectoryW=lambda path: None)), raising=False)
    out = SimpleNamespace(module=module, asked=[], unpacked=None)

    def install(folder):
        out.unpacked = {p.relative_to(folder).as_posix() for p in Path(folder).rglob("*") if p.is_file()}
        out.folders = {p.name for p in Path(folder).rglob("*") if p.is_dir()}
        return SimpleNamespace(returncode=0, stderr=b"")

    def run(*arguments, press=()):
        answers = iter(press)
        out.asked, out.unpacked = [], None
        monkeypatch.setattr(sys, "argv", ["Peddy-Setup.exe", *arguments])
        monkeypatch.setattr(module, "ask", lambda text, kind: out.asked.append(text) or next(answers))
        return module.main()
    monkeypatch.setattr(module, "install", install)
    out.run = run
    return out


OK, CANCEL, YES, NO = 1, 2, 6, 7


def test_it_asks_about_the_outfits_and_says_what_they_take(setup):
    assert setup.run(press=[OK, YES, NO]) == 0
    assert setup.unpacked == {"Peddy.exe", APP, OUTFIT}
    assert "약 7MB" in setup.asked[1] and "약 2MB" in setup.asked[1]
    assert setup.run(press=[OK, NO, NO]) == 0
    assert setup.unpacked == {"Peddy.exe", APP} and "outfits" not in setup.folders     # the app looks for this folder


@pytest.mark.parametrize("press", [[CANCEL], [OK, CANCEL]])
def test_a_cancel_installs_nothing(setup, press):
    assert setup.run(press=press) == 1 and setup.unpacked is None


def test_without_questions_the_outfits_come_too_unless_told(setup):
    assert setup.run("/S") == 0 and OUTFIT in setup.unpacked and not setup.asked
    assert setup.run("/s", "/NoOutfits") == 0 and setup.unpacked == {"Peddy.exe", APP} and not setup.asked
    assert setup.run("/NoOutfits", press=[OK, NO]) == 0 and setup.unpacked == {"Peddy.exe", APP}
