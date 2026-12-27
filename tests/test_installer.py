import hashlib
import io
import json
import threading
import time
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace

import pytest

from peddy import app, installer, updates, win
from peddy.installer import NO_ANSWER, NO_NETWORK, NO_ROOM, NOT_INSTALLED, NOT_SURE, Installer
from peddy.updates import APPS, PEDDY, UNINSTALL, Finder, Updates

PEDDY_, BATTERY, MEMOS, HOTZONE = APPS


def zipped(name, data=b"installer"):
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr(name, data)
    return out.getvalue()


@pytest.fixture
def pc(tmp_path, monkeypatch):
    """A computer with AI Battery and Memos, and a server in place of GitHub.

    .files: path -> bytes; .releases: repo -> what GitHub says; .codes: app -> what its installer returns, or a function;
    .ran: what was started; .on: the apps that run; .startup: name -> what the keys of Windows say."""
    p = SimpleNamespace(files={}, releases={}, status={}, codes={}, ran=[], on=set(), startup={}, said=[], pages=[], keys={},
                        slow=0, cut=None, home=tmp_path / "home", asked=[])

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            p.asked.append(self.path)
            repo = self.path.split("/")[1 if self.path.startswith("/api") is False else 2]
            if self.path.startswith("/api/"):
                body = json.dumps(p.releases.get(repo, {})).encode()
                status = p.status.get(repo, 200 if repo in p.releases else 404)
            else:
                body, status = p.files.get(self.path), 200
                if body is None:
                    body, status = b"", 404
            self.send_response(status)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            for n in range(0, len(body), 4096):
                if p.cut is not None and n >= p.cut and not self.path.startswith("/api/"):
                    self.connection.close()
                    return
                try:
                    self.wfile.write(body[n:n + 4096])
                except OSError:
                    return
                time.sleep(p.slow)

        def log_message(self, *args):
            pass
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    server.daemon_threads = True
    threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True).start()
    monkeypatch.setattr(updates, "API", f"http://127.0.0.1:{server.server_port}/api")
    monkeypatch.setattr(installer, "FILES", f"http://127.0.0.1:{server.server_port}")
    monkeypatch.setattr(installer, "TIDY_S", 0)
    monkeypatch.setenv("no_proxy", "127.0.0.1")

    def put(a, version):
        folder = tmp_path / "Programs" / a.name
        folder.mkdir(parents=True, exist_ok=True)
        (folder / a.exe).write_text(version)
        (folder / "data").write_text(version)
        p.keys[rf"{UNINSTALL}\{a.name}"] = {"DisplayVersion": version, "InstallLocation": str(folder)}
        return folder

    def offer(a, version, data=None, **changed):
        body = zipped(f"{a.setup}.exe", b"MZ" + a.name.encode() * 5000) if data is None else data
        p.files[f"/{a.repo}/releases/download/v{version}/{a.setup}.zip"] = body
        asset = {"name": f"{a.setup}.zip", "size": len(body), "digest": "sha256:" + hashlib.sha256(body).hexdigest(), **changed}
        p.releases[a.repo] = {"tag_name": f"v{version}", "assets": [{"name": "other.exe", "size": 1}, asset]}

    def launch(command, folder):
        path = Path(command[0])
        a = next(a for a in APPS if a.setup and path.name in (f"{a.setup}.exe", a.exe))
        assert Path(folder) == Path.home()
        p.ran.append((path.name, *command[1:]))
        if path.name == a.exe:
            p.on.add(a.mutex)
            return SimpleNamespace(wait=lambda s: 0)
        assert path.read_bytes().startswith(b"MZ")
        code = p.codes.get(a.name, 0)
        if callable(code):
            code = code()
        if code == 0:
            p.on.discard(a.mutex)
            put(a, p.releases[a.repo]["tag_name"][1:])
            p.startup[a.run] = ["new", None]
        return SimpleNamespace(wait=lambda s: code)
    monkeypatch.setattr(win, "launch", launch)
    monkeypatch.setattr(win, "running", lambda mutex: mutex in p.on)
    monkeypatch.setattr(win, "starts_with_windows", lambda name: p.startup.get(name, [None, None]))
    monkeypatch.setattr(win, "start_with_windows", lambda name, was: p.startup.update({name: was}))
    monkeypatch.setattr(p, "put", put, raising=False)
    p.offer = offer
    calls = []

    def new():
        find = Finder(lambda key: p.keys.get(key, {}), lambda path: path.read_text(), tmp_path, tmp_path / "Programs" / "Peddy")
        p.news = Updates(calls.append, path=p.home / "updates.json", find=find)
        p.news.installed = find()
        p.installer = Installer(calls.append, p.news, p.said.append, p.pages.append, p.home / "update")
        p.news.replacing = lambda: p.installer.replacing
        return p.installer

    def turn():
        while calls:
            calls.pop(0)()

    def until(ok, seconds=10):
        end = time.time() + seconds
        while time.time() < end:
            turn()
            if ok():
                return True
            time.sleep(0.005)
        return False
    p.new, p.until, p.idle = new, until, lambda: until(lambda: not p.installer.thread and not calls)
    p.phase = lambda a: j.phase if (j := p.installer.job(a)) else ""
    put(BATTERY, "1.1.0")
    put(MEMOS, "4.1.0")
    new()
    yield p
    server.shutdown()
    server.server_close()


def test_an_app_that_runs_is_replaced_and_started_again(pc):
    pc.offer(BATTERY, "1.2.0")
    pc.on.add(BATTERY.mutex)
    pc.startup[BATTERY.run] = [None, [3, 0, 0]]         # switched off in the tray menu, and in Task Manager
    pc.installer.begin(BATTERY)
    assert pc.idle()
    assert pc.ran == [("AI-Battery-Setup.exe", "/S"), ("AI Battery.exe", "--autostart")]
    assert pc.news.installed["AI Battery"] == "1.2.0" and pc.said[0].title == "AI Battery를 업데이트했어요"
    assert "1.2.0이에요" in pc.said[0].text and pc.pages == []
    assert pc.startup[BATTERY.run] == [None, [3, 0, 0]]
    assert not (pc.home / "update" / "ai-battery").exists() and not pc.installer.active


def test_one_that_does_not_run_is_not_started(pc):
    pc.offer(MEMOS, "4.2.0")
    pc.installer.begin(MEMOS)
    assert pc.idle() and pc.ran == [("Memos-Setup.exe", "/S")]


def test_nothing_is_downloaded_or_run_without_a_press(pc):
    for a in (BATTERY, MEMOS):
        pc.offer(a, "9.0.0")
    for _ in range(5):
        pc.installer.tick()
    assert pc.idle() and pc.asked == [] and pc.ran == []


@pytest.mark.parametrize("changed", [
    {"digest": None}, {"digest": ""}, {"digest": "md5:" + "0" * 32}, {"digest": "sha256:" + "0" * 63}, {"digest": "sha256:" + "0" * 64},
    {"digest": 5}, {"size": 3}, {"size": None}, {"size": True}, {"size": 10**10}, {"name": "Setup.zip"}])
def test_a_file_that_cannot_be_checked_or_is_another_one_is_not_run(pc, changed):
    pc.offer(BATTERY, "1.2.0", **changed)
    pc.on.add(BATTERY.mutex)
    pc.installer.begin(BATTERY)
    assert pc.idle() and pc.ran == []
    assert pc.phase(BATTERY) == "failed" and pc.installer.job(BATTERY).why == NOT_SURE and pc.pages == [BATTERY.page]
    assert "쓰던 버전은 그대로" in pc.said[0].text and pc.news.find()["AI Battery"] == "1.1.0"
    assert not list((pc.home / "update").rglob("*.*"))


@pytest.mark.parametrize("data", [b"no zip", zipped("Other.exe"), zipped("../AI-Battery-Setup.exe")])
def test_a_zip_without_the_installer(pc, data):
    pc.offer(BATTERY, "1.2.0", data)
    pc.installer.begin(BATTERY)
    assert pc.idle() and pc.ran == [] and pc.installer.job(BATTERY).why == NOT_SURE


def test_a_connection_that_breaks_and_another_try(pc):
    pc.offer(BATTERY, "1.2.0", zipped("AI-Battery-Setup.exe", b"MZ" + bytes(__import__("random").Random(1).randbytes(60000))))
    pc.cut = 8192
    pc.installer.begin(BATTERY)
    assert pc.idle() and pc.installer.job(BATTERY).why == NO_NETWORK and pc.pages == [] and pc.ran == []
    pc.cut = None
    pc.installer.begin(BATTERY)
    assert pc.idle() and pc.news.installed["AI Battery"] == "1.2.0" and pc.phase(BATTERY) == ""


def test_without_a_network_or_an_answer(pc, monkeypatch):
    pc.offer(MEMOS, "4.2.0")
    pc.status["Memos"] = 403                # asked too often
    pc.installer.begin(MEMOS)
    assert pc.idle() and pc.installer.job(MEMOS).why == NO_ANSWER and pc.pages == [MEMOS.page]
    monkeypatch.setattr(updates, "API", "http://127.0.0.1:9")
    pc.installer.begin(MEMOS)
    assert pc.idle() and pc.installer.job(MEMOS).why == NO_NETWORK and len(pc.pages) == 1


def test_a_full_disk(pc, monkeypatch):
    pc.offer(BATTERY, "1.2.0")
    monkeypatch.setattr(installer.shutil, "disk_usage", lambda path: SimpleNamespace(free=1000))
    pc.installer.begin(BATTERY)
    assert pc.idle() and pc.installer.job(BATTERY).why == NO_ROOM and pc.ran == [] and len(pc.asked) == 1
    monkeypatch.setattr(installer.shutil, "disk_usage", lambda path: SimpleNamespace(free=10**12))

    def full(file, data):
        raise installer.Failed(NO_ROOM) from OSError(28, "No space left on device")
    monkeypatch.setattr(installer, "_write", full)
    pc.installer.begin(BATTERY)
    assert pc.idle() and pc.installer.job(BATTERY).why == NO_ROOM and pc.ran == []


@pytest.mark.parametrize("first", ["nothing", "program"])
def test_the_old_one_is_back_after_an_installer_that_failed_half_way(pc, first):
    folder = pc.put(BATTERY, "1.1.0")

    def half():
        pc.on.discard(BATTERY.mutex)
        if first == "nothing":
            (folder / BATTERY.exe).unlink()
        else:                               # the disk was full after the program itself
            (folder / BATTERY.exe).write_text("1.2.0 new")
            (folder / "data").unlink()
        pc.startup[BATTERY.run] = ["new", None]
        return 1
    pc.codes["AI Battery"] = half
    pc.on.add(BATTERY.mutex)
    pc.offer(BATTERY, "1.2.0")
    pc.installer.begin(BATTERY)
    assert pc.idle() and pc.installer.job(BATTERY).why == NOT_INSTALLED and pc.pages == [BATTERY.page]
    assert (folder / BATTERY.exe).read_text() == (folder / "data").read_text() == "1.1.0"
    assert pc.ran[-1] == ("AI Battery.exe", "--autostart") and pc.startup[BATTERY.run] == [None, None]
    assert pc.news.installed["AI Battery"] == "1.1.0"


def test_peddy_may_have_ended_while_an_installer_ran(pc):
    folder = pc.put(BATTERY, "1.1.0")
    pc.installer._remember(BATTERY, True, "1.2.0")
    (folder / BATTERY.exe).unlink()
    pc.new().tick()                         # the next start
    assert pc.until(lambda: not (pc.home / "update" / "ai-battery").exists())
    assert (folder / BATTERY.exe).read_text() == "1.1.0" and pc.ran == [("AI Battery.exe", "--autostart")]


def test_an_installer_that_failed_before_it_changed_anything(pc, monkeypatch):
    folder = pc.put(BATTERY, "1.1.0")
    pc.codes["AI Battery"] = 1
    pc.on.add(BATTERY.mutex)                # it still runs, so its files are in use
    pc.offer(BATTERY, "1.2.0")
    monkeypatch.setattr(installer.shutil, "rmtree", lambda path, real=installer.shutil.rmtree, **k: real(path, **k)
                        if Path(path) != folder else pytest.fail("touched"))
    pc.installer.begin(BATTERY)
    assert pc.idle() and pc.installer.job(BATTERY).why == NOT_INSTALLED and pc.ran == [("AI-Battery-Setup.exe", "/S")]


def test_the_backup_stays_if_the_old_one_cannot_be_put_back_yet(pc, monkeypatch):
    folder, real, held = pc.put(BATTERY, "1.1.0"), installer.shutil.copytree, [True]

    def copy(a, b, **k):
        if Path(b) == folder and held:
            raise OSError(32, "in use")
        return real(a, b, **k)
    monkeypatch.setattr(installer.shutil, "copytree", copy)
    pc.codes["AI Battery"] = lambda: (folder / "data").unlink() or 1
    pc.offer(BATTERY, "1.2.0")
    pc.installer.begin(BATTERY)
    assert pc.idle() and pc.phase(BATTERY) == "failed" and (pc.home / "update" / "ai-battery" / "undo.json").exists()
    held.clear()
    pc.new().tick()                         # the next start
    assert pc.until(lambda: not (pc.home / "update" / "ai-battery").exists())
    assert (folder / "data").read_text() == "1.1.0"


def test_an_installer_that_says_it_is_done_but_is_not(pc):
    pc.offer(MEMOS, "4.2.0")
    pc.codes["Memos"] = lambda: pc.releases["Memos"].update(tag_name="v4.1.0") or 0
    pc.installer.begin(MEMOS)
    assert pc.idle() and pc.installer.job(MEMOS).why == NOT_INSTALLED


def test_a_program_that_windows_does_not_let_start(pc, monkeypatch):
    def blocked(command, folder):
        raise OSError(4551, "blocked")
    monkeypatch.setattr(win, "launch", blocked)
    pc.offer(MEMOS, "4.2.0")
    pc.installer.begin(MEMOS)
    assert pc.idle() and pc.installer.job(MEMOS).why == NOT_INSTALLED and pc.pages == [MEMOS.page]


def test_memos_that_cannot_be_closed_is_replaced_once_it_is(pc):
    pc.offer(MEMOS, "4.2.0")
    pc.on.add(MEMOS.mutex)
    pc.codes["Memos"] = lambda: 2 if MEMOS.mutex in pc.on else 0
    pc.installer.begin(MEMOS)
    assert pc.idle() and pc.phase(MEMOS) == "open" and pc.said[0].title == "Memos를 닫으면 업데이트할게요"
    assert pc.installer.job(MEMOS).text == pc.said[0].title and pc.installer.active
    for _ in range(3):                      # it is still open: nothing is tried
        pc.installer.tick()
    assert pc.idle() and len(pc.ran) == 1
    asked = len(pc.asked)
    pc.on.clear()                           # you close it
    pc.installer.tick()
    assert pc.idle() and pc.news.installed["Memos"] == "4.2.0" and len(pc.asked) == asked       # not downloaded again
    assert pc.ran[1:] == [("Memos-Setup.exe", "/S"), ("Memos.exe",)]


def test_hotzone_converter_ends_by_itself_after_a_conversion(pc):
    pc.put(HOTZONE, "0.4.0")
    pc.offer(HOTZONE, "0.5.0")
    pc.on.add(HOTZONE.mutex)
    pc.codes["Hotzone Converter"] = 2       # the conversion took too long
    pc.installer.begin(HOTZONE)
    assert pc.idle() and pc.phase(HOTZONE) == "open"
    assert pc.said[0].title == "Hotzone Converter를 닫으면 업데이트할게요" and "변환" in pc.said[0].text
    pc.on.clear()
    pc.codes["Hotzone Converter"] = 0
    pc.installer.tick()
    assert pc.idle() and pc.news.installed["Hotzone Converter"] == "0.5.0"
    assert pc.ran == [("Hotzone-Converter-Setup.exe", "/S")] * 2 + [("HotzoneConverter.exe",)]


def test_one_that_is_said_to_be_open_but_is_not(pc):
    """E.g. an unpacked 0.3.0 runs beside the installed one, which Peddy cannot see. It is not tried forever."""
    pc.put(HOTZONE, "0.4.0")
    pc.offer(HOTZONE, "0.5.0")
    pc.codes["Hotzone Converter"] = 2
    pc.installer.begin(HOTZONE)
    assert pc.idle() and pc.phase(HOTZONE) == "open"        # it may have been closed just now
    for _ in range(4):
        pc.installer.tick()
        assert pc.idle()
    assert pc.phase(HOTZONE) == "failed" and len(pc.ran) == 2 and pc.pages == [HOTZONE.page]
    assert pc.news.find()["Hotzone Converter"] == "0.4.0"


def test_a_checked_file_that_was_changed_while_it_waited(pc):
    pc.offer(MEMOS, "4.2.0")
    pc.on.add(MEMOS.mutex)
    pc.codes["Memos"] = 2
    pc.installer.begin(MEMOS)
    assert pc.idle()
    pc.installer.job(MEMOS).setup.write_bytes(b"MZ something else")
    pc.on.clear()
    pc.installer.tick()
    assert pc.idle() and pc.installer.job(MEMOS).why == NOT_SURE and len(pc.ran) == 1


def test_a_second_press_does_nothing_and_a_cancel_stops_it(pc):
    pc.offer(BATTERY, "1.2.0", zipped("AI-Battery-Setup.exe", b"MZ" + __import__("random").Random(1).randbytes(400_000)))
    pc.slow = 0.01
    pc.installer.begin(BATTERY)
    assert pc.until(lambda: pc.installer.job(BATTERY).part > 0)
    job = pc.installer.job(BATTERY)
    pc.installer.begin(BATTERY)
    assert pc.installer.job(BATTERY) is job and pc.installer.queue == []
    pc.installer.cancel(BATTERY)
    assert pc.phase(BATTERY) == "" and pc.idle()
    assert pc.ran == [] and pc.said == [] and not (pc.home / "update" / "ai-battery").exists()
    pc.slow = 0
    pc.installer.begin(BATTERY)
    assert pc.idle() and pc.news.installed["AI Battery"] == "1.2.0"


def test_several_go_one_after_the_other_and_peddy_last(pc):
    pc.put(PEDDY, "0.12.0")
    order, at_once = [], []

    def ran(name, code=0):
        def f():
            order.append(name)
            at_once.append(sum(j.phase in ("load", "install") for j in pc.installer.jobs.values()))
            return code
        return f
    pc.codes.update({"AI Battery": ran("AI Battery"), "Memos": ran("Memos"), "Peddy": ran("Peddy", 1)})
    pc.slow = 0.02
    for a, v in ((PEDDY, "0.13.0"), (BATTERY, "1.2.0"), (MEMOS, "4.2.0")):
        pc.offer(a, v)
    pc.installer.begin(PEDDY)               # it is already downloaded when the others come
    assert pc.until(lambda: pc.phase(PEDDY) == "load")
    pc.installer.begin(BATTERY)
    pc.installer.begin(MEMOS)
    assert pc.idle() and order == ["AI Battery", "Memos", "Peddy"] and set(at_once) == {1}
    assert sum("peddy/releases/download" in path for path in pc.asked) == 1


def test_peddy_replaces_itself(pc):
    """Its installer ends this Peddy; the next one says how it went."""
    pc.put(PEDDY, "0.12.0")
    pc.offer(PEDDY, "0.13.0")
    seen = []
    pc.codes["Peddy"] = lambda: seen.append(json.loads((pc.home / "updates.json").read_text())["updating"]) or time.sleep(0.2) or 1
    pc.installer.begin(PEDDY)
    assert pc.until(lambda: pc.phase(PEDDY) == "install") and pc.installer.replacing == "Peddy"
    pc.installer.begin(MEMOS)               # there is no use in starting another now
    assert pc.installer.job(MEMOS) is None
    assert pc.idle() and pc.ran == [("Peddy-Setup.exe", "/Update")] and seen[0]["version"] == "0.13.0"
    assert pc.phase(PEDDY) == "failed" and pc.pages == [PEDDY.page]          # still here: it did not work
    assert pc.new().news.outcome() is None                                   # and that has been said


@pytest.mark.parametrize("version, ago, said", [("0.0.1", 5, (True, True)), ("99.0.0", 5, (False, True)), ("99.0.0", 9999, (False, False))])
def test_after_the_start_it_is_known_how_it_went(pc, version, ago, said):
    pc.news.updating(version)
    data = json.loads((pc.home / "updates.json").read_text())
    data["updating"]["at"] = str(int(time.time()) - ago)
    (pc.home / "updates.json").write_text(json.dumps(data))
    news = pc.new().news
    assert news.outcome() == (version, *said) and news.outcome() is None
    assert pc.new().news.outcome() is None


def test_what_is_being_replaced_stays_in_the_list(pc):
    pc.installer.jobs["Memos"] = installer.Job(MEMOS, "install")
    pc.news.can = {"Memos"}
    pc.news._done({"Peddy": "0.12.0"}, {}, [], "", set())
    assert pc.news.installed["Memos"] == "4.1.0" and pc.news.can == {"Memos"} and MEMOS not in pc.news.missing()


def test_quitting_waits_for_an_app_that_is_being_replaced():
    a = app.App.__new__(app.App)
    done, later = [], []
    a.pet, a.settings, a.installer = None, {}, SimpleNamespace(replacing="Memos")
    a.root = SimpleNamespace(after=lambda ms, fn: later.append(fn), destroy=lambda: done.append(1))
    a.quit()
    assert not done and later
    a.installer.replacing = ""
    later.pop()()
    assert done
    a.installer.replacing = "Peddy"         # its own installer asks it to
    a.quit(now=True)
    assert len(done) == 2


def test_only_https_after_github(monkeypatch):
    r = installer._Redirects()
    ask = lambda old, new: r.redirect_request(installer.urllib.request.Request(old), None, 302, "", {}, new)
    assert ask("https://github.com/x", "https://objects.example/x").full_url == "https://objects.example/x"
    with pytest.raises(OSError):
        ask("https://github.com/x", "http://objects.example/x")
    assert installer.FILES == "https://github.com/addy-x" and updates.API == "https://api.github.com/repos/addy-x"


@pytest.mark.skipif(__import__("sys").platform != "win32", reason="Windows' own calls")
def test_on_windows():
    import ctypes
    import sys
    import winreg
    assert not win.running(r"Local\peddy-test")
    handle = ctypes.windll.kernel32.CreateMutexW(None, False, r"Local\peddy-test")
    assert win.running(r"Local\peddy-test")
    ctypes.windll.kernel32.CloseHandle(handle)
    assert win.launch([sys.executable, "-c", "import os, sys; sys.exit(7 if 'TCL_LIBRARY' not in os.environ else 1)"], Path.home()).wait(30) == 7
    name = "peddy-test"
    try:
        win.start_with_windows(name, [None, [3] + [0] * 11])
        assert win.starts_with_windows(name) == [None, [3] + [0] * 11]
    finally:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, win.APPROVED, 0, winreg.KEY_SET_VALUE) as k:
            winreg.DeleteValue(k, name)
