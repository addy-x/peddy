import importlib.util
import threading
from pathlib import Path

import pytest

from peddy import installer, updates
from peddy.updates import PEDDY

spec = importlib.util.spec_from_file_location("try_update", Path(__file__).parent.parent / "packaging" / "try_update.py")
try_update = importlib.util.module_from_spec(spec)
spec.loader.exec_module(try_update)


def test_the_copy_asks_this_computer_and_the_project_stays_as_it_is(tmp_path):
    before = (try_update.ROOT / "peddy" / "updates.py").read_text("utf-8")
    try_update.copy(tmp_path / "old", try_update.OLD, True)
    try_update.copy(tmp_path / "new", try_update.NEW, False)
    read = lambda name, file: (tmp_path / name / "peddy" / file).read_text("utf-8")
    assert '__version__ = "0.12.1"' in read("old", "__init__.py") and '__version__ = "0.12.2"' in read("new", "__init__.py")
    assert f'API = "{try_update.HERE}/api"' in read("old", "updates.py") and f'FILES = "{try_update.HERE}"' in read("old", "installer.py")
    assert read("new", "updates.py") == before == (try_update.ROOT / "peddy" / "updates.py").read_text("utf-8")
    assert (tmp_path / "new" / "packaging" / "install.ps1").read_bytes().startswith(b"\xef\xbb\xbf")
    assert not (tmp_path / "new" / ".git").exists()


@pytest.mark.parametrize("wrong", [False, True])
def test_what_it_serves_is_what_an_update_takes(tmp_path, monkeypatch, wrong):
    zipped = tmp_path / "Peddy-Setup.zip"
    zipped.write_bytes(bytes(range(256)) * 1000)
    s = try_update.server(zipped, wrong, port=0)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    monkeypatch.setenv("no_proxy", "127.0.0.1")
    here = f"http://127.0.0.1:{s.server_port}"
    monkeypatch.setattr(updates, "API", f"{here}/api")
    try:
        assert updates.ask(PEDDY) == try_update.NEW and updates.ask(updates.APPS[1]) == ""
        wanted, to = installer.release(PEDDY), tmp_path / "got"
        get = lambda: installer.download(f"{here}/peddy/releases/download/{wanted.tag}/{zipped.name}", to, wanted, installer.Job(PEDDY))
        if wrong:
            with pytest.raises(installer.Failed):
                get()
        else:
            get()
            assert to.read_bytes() == zipped.read_bytes()
    finally:
        s.shutdown()
        s.server_close()
