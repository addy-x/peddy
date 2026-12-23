import json
from types import SimpleNamespace

import pytest

from peddy import app, art, pet, sources, store


@pytest.fixture
def make(tmp_path, monkeypatch):
    """An App without a window; `opened` and `closed` are the pets whose window was opened or closed."""
    monkeypatch.setattr(store, "SETTINGS", tmp_path / "home" / "settings.json")
    opened, closed = [], []
    monkeypatch.setattr(pet, "PetWindow", lambda a, p: opened.append(p.name) or SimpleNamespace(
        pet=p, bubble=None, close=lambda: closed.append(p.name)))

    def build(settings=None):
        a = app.App.__new__(app.App)
        a.settings, a.pet, a.notify, a.update_tray = settings or {}, None, None, None
        a.pets = art.catalog((art.BUILT_IN,))
        a.opened, a.closed = opened, closed
        return a
    return build


def test_hiding_picking_and_showing(make):
    a = make()
    a.apply_pet()                # shown from the first start
    a.set_shown(False)
    assert a.closed == [art.DEFAULT] and a.pet is None
    a.pick_pet("솜나방")
    assert a.opened == [art.DEFAULT, "솜나방"]
    assert json.loads(store.SETTINGS.read_text("utf-8")) == {"shown": True, "pet": "솜나방"}


def test_a_picked_pet_whose_picture_is_gone(make):
    assert make({"pet": "불사조"}).pet_name() == make().pet_name() == art.DEFAULT


def test_a_bad_picture_hides_the_pet_and_says_so(make, monkeypatch):
    def broken(a, p):
        raise OSError("not a picture")
    monkeypatch.setattr(pet, "PetWindow", broken)
    a, told = make(), []
    a.notify = lambda text, title: told.append(text)
    a.apply_pet()
    assert a.pet is None and not a.shown() and "그림" in told[0]


def test_reading_goes_on_after_an_error(make, monkeypatch):
    def broken():
        raise RuntimeError("bad round")
    monkeypatch.setattr(sources, "read_all", broken)
    a, later = make(), []
    a.root = SimpleNamespace(after=lambda ms, fn: later.append(ms))
    a.tick()
    assert later == [app.READ_MS]


def test_the_tray_icon_is_the_pet(make):
    a = make({"pet": "솜나방"})
    assert app.tray_image(a).size == (64, 64)
    assert app.tray_image(a).tobytes() != app.tray_image(make()).tobytes()
