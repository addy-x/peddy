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
    out = SimpleNamespace(module=module, asked=[], unpacked=None, code=0, target=module.TARGET)

    def install(folder, *more):
        out.more = more
        out.unpacked = {p.relative_to(folder).as_posix() for p in Path(folder).rglob("*") if p.is_file()}
        out.folders = {p.name for p in Path(folder).rglob("*") if p.is_dir()}
        if isinstance(out.code, Exception):
            raise out.code
        return SimpleNamespace(returncode=out.code, stderr=b"")

    def run(*arguments, press=()):
        answers = iter(press)
        out.asked, out.unpacked = [], None
        monkeypatch.setattr(sys, "argv", ["Peddy-Setup.exe", *arguments])
        monkeypatch.setattr(module, "ask", lambda text, kind: out.asked.append(text) or next(answers))
        return module.main()
    monkeypatch.setattr(module, "install", install)
    monkeypatch.setattr(module, "start", lambda: out.started.append(1))
    out.started = []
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


@pytest.mark.parametrize("worn", [True, False])
def test_an_update_keeps_what_you_had_and_starts_peddy_again(setup, worn):
    setup.target.mkdir(parents=True)
    (setup.target / "Peddy.exe").write_bytes(b"old")
    if worn:
        setup.module.WORN.mkdir(parents=True)
    assert setup.run("/Update") == 0 and not setup.asked and setup.more == ("-Update",)
    assert (OUTFIT in setup.unpacked) == worn and setup.started == [1]


@pytest.mark.parametrize("code", [1, OSError("disk full")])
def test_an_update_that_fails_starts_the_old_one(setup, code):
    setup.target.mkdir(parents=True)
    (setup.target / "Peddy.exe").write_bytes(b"old")
    setup.code = code
    assert setup.run("/Update") == 1 and setup.started == [1] and not setup.asked      # no window about an error either


def test_other_ways_to_install_do_not_keep_the_startup_setting(setup):
    assert setup.run("/S") == 0 and setup.more == () and setup.started == []
