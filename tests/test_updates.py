import json
import sys
import threading
from datetime import date
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from types import SimpleNamespace

import pytest
from PIL import Image, ImageFont

from peddy import __version__, app, store, updates, whatsnew
from peddy.updates import APPS, PEDDY, RUN, UNINSTALL, Finder, Notice, Updates, ending, newer, news, number, program, tidy

BATTERY, MEMOS, HOTZONE = APPS[1:]


# ---- numbers and words

def test_versions_are_compared_as_numbers():
    assert number("v4.10.0") == (4, 10) and number(" 4.2 ") == number("4.2.0.0") == (4, 2)
    assert newer("4.10.0", "4.9.1") and newer("v0.13.0", "0.12.0") and newer("1.0.1", "1.0")
    assert not newer("4.1.0", "4.1") and not newer("4.0.9", "4.1.0")
    for odd in (None, "", "latest", "1.0-beta", "1.0.0.0.0", "9" * 40, "٤.١", 4, ["4"], "4.2.0\n받기"):
        assert number(odd) is None and not newer(odd, "0.1") and not newer("9.0", odd)
    assert [tidy(t) for t in ("v4.2.0", "0.3.0.0", "1.2.3.4", "10.0.0")] == ["4.2.0", "0.3.0", "1.2.3.4", "10.0.0"]


def test_the_ending_fits_the_number():
    said = [ending(f"4.2.{n}", "이", "가") for n in range(10)]
    assert "".join(s[-1] for s in said) == "이이가이가가이이이가"
    n = Notice(MEMOS, "4.2.0", "4.1.2")
    assert (n.title, n.now) == ("Memos 4.2.0이 나왔어요", "지금 쓰는 버전은 4.1.2예요")
    said = [Notice(MEMOS, f"4.2.{i}", "4").going for i in range(10)]
    assert [i for i, s in enumerate(said) if f"4.2.{i}으로 업" in s] == [0, 3, 6] and all("로 업데이트" in s for s in said)


def test_what_the_pet_says():
    memos, peddy = Notice(MEMOS, "4.2.0", "4.1.0"), Notice(PEDDY, "0.13.0", "0.12.0")
    assert (news([memos]).title, news([memos]).text) == ("Memos 새 버전이 나왔어요", "저를 누르면 다운로드할 수 있어요")
    can = [Notice(PEDDY, "0.13.0", "0.12.0", True), memos]
    assert news(can).text.endswith("\n저를 누르면 업데이트할 수 있어요")
    assert news([peddy, memos]).title == "새 버전이 2개 나왔어요"
    assert news([peddy, memos]).text == "Peddy 0.13.0 · Memos 4.2.0\n저를 누르면 다운로드할 수 있어요"
    every = news([Notice(a, "10.10.10", "1.0") for a in APPS]).text.split("\n")
    assert len(every) == 5 and max(map(len, every)) <= updates.WIDEST and all(any(a.name in l for l in every) for a in APPS)


def test_only_the_pages_of_these_apps_are_opened():
    assert [a.page for a in APPS] == [f"https://github.com/addy-x/{r}/releases/latest"
                                      for r in ("peddy", "ai-battery", "Memos", "hotzone-converter")]


@pytest.mark.parametrize("dark", [False, True])
def test_every_app_has_a_picture(dark):
    for a in APPS:
        img = a.icon(32, dark)
        assert img.size == (32, 32) and img.mode == "RGBA" and img.getchannel("A").getbbox()


def test_a_line_of_the_menu_of_apps():
    font = ImageFont.load_default(12)
    # the letters of the test font are not Hangul, which does not matter for the places
    lines = [app.app_line(a, font, font, (0, 0, 0), lambda v: round(v * 1.5)) for a in APPS[1:]]
    assert len({line.size for line in lines}) == 1 and lines[0].height == 69
    assert len({line.tobytes() for line in lines}) == 3
    assert app.app_line(MEMOS, font, font, (255, 255, 255), round).tobytes() != app.app_line(MEMOS, font, font, (0, 0, 0), round).tobytes()


# ---- what is installed

def test_the_program_of_a_run_entry():
    path = r"C:\Tools\Hot zone\HotzoneConverter.exe"
    for command in (f'"{path}"', path, f'"{path}" --autostart', f"{path} --autostart"):
        assert str(program(command)) == path
    assert program(None) is program(7) is program("") is program("notepad") is None


@pytest.fixture
def pc(tmp_path):
    """A computer: `put` unpacks a program, `keys` is its registry."""
    class PC:
        keys, versions = {}, {}

        def put(self, folder, exe, version=""):
            path = tmp_path / folder / exe
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"MZ")
            self.versions[path] = version
            return path

        def install(self, a, version):
            path = self.put(f"Programs/{a.name}", a.exe, version)
            self.keys[rf"{UNINSTALL}\{a.name}"] = {"DisplayVersion": version, "InstallLocation": str(path.parent)}
            return path

        def log(self, *lines):
            path = tmp_path / "HotzoneConverter" / "hotzone.log"
            path.parent.mkdir(exist_ok=True)
            path.write_text("\n".join(lines), "utf-8")

        def look(self):
            return Finder(lambda key: self.keys.get(key, {}), self.versions.__getitem__, tmp_path)()
    return PC()


def test_an_empty_computer_has_only_peddy(pc):
    assert pc.look() == {"Peddy": __version__}


def test_installed_apps_are_found_with_their_version(pc):
    pc.install(BATTERY, "1.1.0")
    exe = pc.install(MEMOS, "4.1.0")
    assert pc.look() == {"Peddy": __version__, "AI Battery": "1.1.0", "Memos": "4.1.0"}
    exe.unlink()                    # the folder was thrown away, the entry stayed
    assert "Memos" not in pc.look()


def test_peddy_replaces_only_itself(pc, tmp_path):
    exe = pc.install(PEDDY, "0.13.0")
    find = lambda here: Finder(lambda key: pc.keys.get(key, {}), pc.versions.__getitem__, tmp_path, here)
    assert find(exe.parent).folder(PEDDY) == exe.parent
    assert find(tmp_path).folder(PEDDY) is find(None).folder(PEDDY) is None        # started from its source, or another copy
    pc.install(MEMOS, "4.1.0")
    assert find(None).folder(MEMOS) and find(None).folder(HOTZONE) is None


def test_an_entry_with_odd_values(pc):
    pc.install(MEMOS, "4.1.0")
    entry = pc.keys[rf"{UNINSTALL}\Memos"]
    entry["DisplayVersion"] = "?"
    assert pc.look()["Memos"] == "4.1.0"        # that of the program itself
    entry["InstallLocation"] = 5
    assert "Memos" not in pc.look()


def test_a_memos_from_before_it_was_installed(pc):
    exe = pc.put("Desktop", "Memos.exe")
    pc.keys[RUN] = {"MemoitApp": f'"{exe}"', "AI Battery": f'"{pc.put("Python", "pythonw.exe", "3.13.0")}" -m ai_battery'}
    assert pc.look() == {"Peddy": __version__, "Memos": ""}     # there, but it cannot be told how old


def test_hotzone_is_found_where_it_was_unpacked(pc):
    exe = pc.put("Tools", HOTZONE.exe, "0.3.0")
    pc.keys[RUN] = {"HotzoneConverter": f'"{exe}"'}
    assert pc.look()["Hotzone Converter"] == "0.3.0"
    pc.keys.clear()                 # it does not start with Windows any more
    assert "Hotzone Converter" not in pc.look()
    pc.log("INFO 시작 (버전 0.2.0)", 'INFO 시작 프로그램 등록: "C:\\old\\HotzoneConverter.exe"', f'INFO 시작 프로그램 등록: "{exe}"', "INFO 시작 프로그램 해제")
    assert pc.look()["Hotzone Converter"] == "0.3.0"
    exe.unlink()
    assert "Hotzone Converter" not in pc.look()


def test_hotzone_can_be_updated_once_it_is_installed(pc, tmp_path):
    exe = pc.put("Tools", HOTZONE.exe, "0.3.0")         # the unpacked one can stay there
    pc.keys[RUN] = {"HotzoneConverter": f'"{exe}"'}
    find = Finder(lambda key: pc.keys.get(key, {}), pc.versions.__getitem__, tmp_path)
    assert find()["Hotzone Converter"] == "0.3.0" and find.folder(HOTZONE) is None      # only "다운로드"
    installed = pc.install(HOTZONE, "0.4.0")
    assert find()["Hotzone Converter"] == "0.4.0" and find.folder(HOTZONE) == installed.parent


@pytest.mark.skipif(sys.platform != "win32", reason="the registry and the version of a program")
def test_on_windows():
    import winreg

    from peddy.win import file_version
    assert file_version(sys.executable).startswith(f"{sys.version_info[0]}.{sys.version_info[1]}.")
    assert file_version(__file__) == file_version(r"C:\nothing.exe") == ""
    key = r"Software\peddy-test"
    try:
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, key) as k:
            winreg.SetValueEx(k, "DisplayVersion", 0, winreg.REG_SZ, "4.1.0")
            winreg.SetValueEx(k, "EstimatedSize", 0, winreg.REG_DWORD, 7)
        assert updates._values(key) == {"DisplayVersion": "4.1.0", "EstimatedSize": 7}
    finally:
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, key)
    assert updates._values(key) == {}
    assert Finder()()["Peddy"] == __version__


# ---- what GitHub says

@pytest.fixture
def github(monkeypatch):
    """A server in place of GitHub. `answers` is repo -> (status, body)."""
    class Server:
        answers, asked = {}, []

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            Server.asked.append((self.path, dict(self.headers)))
            status, body = Server.answers.get(self.path.split("/")[1], (404, b"{}"))
            self.send_response(status)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass
    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True).start()
    monkeypatch.setattr(updates, "API", f"http://127.0.0.1:{server.server_port}")
    monkeypatch.setenv("no_proxy", "127.0.0.1")
    Server.asked.clear()
    Server.answers.clear()
    yield Server
    server.shutdown()
    server.server_close()


def test_asking_for_the_newest_release(github):
    github.answers["Memos"] = 200, json.dumps({"tag_name": "v4.2.0", "html_url": "https://example.com/x"}).encode()
    assert updates.ask(MEMOS) == "4.2.0"
    path, headers = github.asked[0]
    assert path == "/Memos/releases/latest"
    assert {k.lower() for k in headers} <= {"accept-encoding", "host", "user-agent", "accept", "connection"}
    assert headers["User-Agent"] == "Peddy"                      # nothing about you or this computer
    assert updates.ask(BATTERY) == ""                            # no release yet
    github.answers["Memos"] = 200, b'{"tag_name": "nightly"}'
    assert updates.ask(MEMOS) == ""


@pytest.mark.parametrize("status, body", [
    (403, b'{"message": "rate limit"}'), (500, b""), (200, b"<html>sign in</html>"), (200, b"[]"), (200, b""), (200, b"\xff\xfe"),
    (200, b'{"message": "x"}')])
def test_an_answer_that_is_none(github, status, body):
    github.answers["Memos"] = status, body
    with pytest.raises((OSError, ValueError)):
        updates.ask(MEMOS)


def test_without_a_network(monkeypatch):
    monkeypatch.setattr(updates, "API", "http://127.0.0.1:9")
    monkeypatch.setenv("no_proxy", "127.0.0.1")
    with pytest.raises(OSError):
        updates.ask(MEMOS)


# ---- the rounds

@pytest.fixture
def make(tmp_path, monkeypatch):
    """Updates whose threads run at once. `pc` is what is installed, `web` what GitHub has (an error is raised)."""
    class Now(threading.Thread):
        def start(self):
            self.run()
    monkeypatch.setattr(updates.threading, "Thread", Now)

    def build(pc, web):
        def ask(a):
            u.asks.append(a.name)
            if isinstance(web.get(a.name, ""), Exception):
                raise web[a.name]
            return web.get(a.name, "")
        u = Updates(lambda fn: fn(), lambda: u.changes.append(1), tmp_path / "home" / "updates.json", lambda: dict(pc), ask, lambda: build.now)
        u.asks, u.changes = [], []
        return u
    build.now = 0.0

    def wait(u, seconds, on=True):
        for _ in range(int(seconds // updates.SCAN_S) + 1):
            build.now += updates.SCAN_S
            u.tick(on)
    build.wait = wait
    return build


def on_day(monkeypatch, *day):
    monkeypatch.setattr(updates, "date", type("Day", (date,), {"today": classmethod(lambda cls: date(*day))}))


def names(u):
    return [(n.app.name, n.new) for n in u.notices()]


def test_only_installed_apps_are_asked_for_and_once_a_day(make, monkeypatch):
    on_day(monkeypatch, 2026, 12, 28)
    pc, web = {"Peddy": "0.12.0", "Memos": "4.1.0"}, {"Peddy": "0.13.0", "Memos": "4.2.0", "AI Battery": "9.0"}
    u = make(pc, web)
    assert u.missing() == [] and u.notices() == []          # nothing is known yet
    make.wait(u, 7200)
    assert u.asks == ["Peddy", "Memos"] and names(u) == [("Peddy", "0.13.0"), ("Memos", "4.2.0")]
    assert [a.name for a in u.missing()] == ["AI Battery", "Hotzone Converter"]
    assert len(u.changes) == 1
    again = make(pc, web)                                   # Peddy is started again the same day
    make.wait(again, 60)
    assert again.asks == [] and names(again) == names(u) and again.to_say() is None
    on_day(monkeypatch, 2026, 12, 29)
    make.wait(u, 60)
    assert u.asks == ["Peddy", "Memos"] * 2


def test_nothing_goes_out_while_it_is_switched_off(make):
    u = make({"Peddy": "0.12.0"}, {"Peddy": "0.13.0"})
    make.wait(u, 3600, on=False)
    assert u.asks == [] and len(u.missing()) == 3            # what is installed is seen all the same
    make.wait(u, 0)
    assert u.asks == ["Peddy"]


def test_installing_takes_an_app_from_the_menu_and_asks_for_it(make):
    pc = {"Peddy": "0.12.0"}
    u = make(pc, {"Memos": "4.2.0"})
    make.wait(u, 60)
    pc["Memos"] = "4.1.0"
    make.wait(u, 0)
    assert [a.name for a in u.missing()] == ["AI Battery", "Hotzone Converter"] and names(u) == [("Memos", "4.2.0")]
    pc["Memos"] = "4.2.0"            # updated
    make.wait(u, 0)
    assert names(u) == []
    pc.update({"AI Battery": "1", "Hotzone Converter": ""})
    make.wait(u, 0)
    assert u.missing() == [] and "Hotzone Converter" not in u.asks      # its version cannot be told


def test_putting_off_is_for_these_versions_only(make, monkeypatch):
    on_day(monkeypatch, 2026, 12, 28)
    pc, web = {"Peddy": "0.12.0", "Memos": "4.1.0"}, {"Peddy": "0.13.0", "Memos": "4.2.0"}
    u = make(pc, web)
    make.wait(u, 60)
    u.later()
    assert names(u) == [] and names(make(pc, web)) == []
    on_day(monkeypatch, 2026, 12, 29)
    web["Memos"] = "4.3.0"
    u = make(pc, web)
    make.wait(u, 60)
    assert names(u) == [("Memos", "4.3.0")] and u.to_say().title == "Memos 새 버전이 나왔어요"


def test_it_is_said_once_after_the_start_and_then_only_when_there_is_more(make, monkeypatch):
    on_day(monkeypatch, 2026, 12, 28)
    pc, web = {"Peddy": "0.12.0", "Memos": "4.1.0"}, {"Peddy": "0.13.0"}
    u = make(pc, web)
    make.wait(u, 60)
    assert u.to_say().title == "Peddy 새 버전이 나왔어요" and u.to_say() is None
    on_day(monkeypatch, 2026, 12, 29)       # Peddy stays on
    make.wait(u, 60)
    assert u.to_say() is None and names(u)
    on_day(monkeypatch, 2026, 12, 30)
    web["Memos"] = "4.2.0"
    make.wait(u, 60)
    assert u.to_say().title == "새 버전이 2개 나왔어요"
    on_day(monkeypatch, 2026, 12, 31)       # the computer was off
    u = make(pc, web)
    make.wait(u, 60)
    assert u.to_say().title == "새 버전이 2개 나왔어요"


def test_without_an_answer_it_asks_again_less_and_less_often(make, monkeypatch):
    on_day(monkeypatch, 2026, 12, 28)
    pc, web = {"Peddy": "0.12.0", "Memos": "4.1.0"}, {"Peddy": OSError("no network"), "Memos": "4.2.0"}
    u = make(pc, web)
    make.wait(u, 24 * 3600 - 60)
    assert u.asks.count("Memos") == 1 and 5 <= u.asks.count("Peddy") <= 9
    assert names(u) == [("Memos", "4.2.0")] and u.to_say()
    web["Peddy"] = "0.13.0"
    make.wait(u, updates.RETRY_S[-1])
    assert names(u) == [("Peddy", "0.13.0"), ("Memos", "4.2.0")] and u.failed == 0
    web["Peddy"], u.asked = RuntimeError("odd"), {}      # what was known stays
    make.wait(u, 60)
    assert ("Peddy", "0.13.0") in names(u) and not u.busy


def test_an_error_while_looking_does_not_end_it(make):
    pc = {"Peddy": "0.12.0"}
    u = make(pc, {"Peddy": "0.13.0"})
    find, u.find = u.find, lambda: 1 / 0
    make.wait(u, 60)
    assert not u.busy and u.installed is None and u.asks == []
    u.find = find
    make.wait(u, 60)
    assert names(u) == [("Peddy", "0.13.0")]


@pytest.mark.parametrize("text", ["", "[]", "{", '{"latest": 5, "asked": {"Memos": 3}, "put_off": ["Memos"]}', '{"latest": {"Memos": "../x"}}'])
def test_a_broken_file_is_as_good_as_none(make, tmp_path, text):
    (tmp_path / "home").mkdir()
    (tmp_path / "home" / "updates.json").write_text(text, "utf-8")
    u = make({"Peddy": "0.12.0", "Memos": "4.1.0"}, {"Memos": "4.2.0"})
    assert u.notices() == []
    make.wait(u, 60)
    assert names(u) == [("Memos", "4.2.0")]
    assert set(store.read_json(u.path)) == {"latest", "asked", "put_off", "updating", "ran"}


def test_a_full_disk_does_not_stop_it(make, monkeypatch):
    def full(path, data):
        raise OSError("disk full")
    monkeypatch.setattr(store, "write_json", full)
    u = make({"Peddy": "0.12.0"}, {"Peddy": "0.13.0"})
    make.wait(u, 60)
    u.later()
    assert names(u) == []


# ---- in the app

def test_the_switch_and_what_the_pet_says(make):
    a = app.App.__new__(app.App)
    a.settings, said = {}, []
    a.pet = type("Pet", (), {"announce": lambda self, line, keep: said.append((line.title, keep))})()
    a.updates = make({"Peddy": "0.12.0"}, {"Peddy": "0.13.0"})
    a.unsaid, a.installer = [], SimpleNamespace(tick=lambda: None, forget=lambda: ())
    for _ in range(4):
        make.now += updates.SCAN_S
        a.look_for_updates()
    assert said == [("Peddy 새 버전이 나왔어요", updates.KEEP_S)] and len(a.notices()) == 1
    a.settings["updates"] = False
    assert a.notices() == []
    a.settings["updates"] = True
    a.later()
    assert a.notices() == []


@pytest.mark.parametrize("before, said", [
    (None, []),                                                                         # the very first start
    ({"latest": {"Peddy": "0.14.0"}, "updating": {"version": __version__, "at": "1"}}, ["업데이트했어요"]),     # by 0.13.0, as it writes it
    ({"latest": {}}, ["업데이트했어요"]),                                                # by hand over 0.13.0
    ({"ran": "0.1.0"}, ["업데이트했어요"]), ({"ran": __version__}, []), ({"ran": "99.0.0"}, []),
    ({"ran": "0.13.0", "updating": {"version": "99.0.0", "at": "1"}}, ["업데이트하지 못했어요"])])
def test_the_first_start_of_a_new_version_tells_what_is_new(tmp_path, before, said):
    path = tmp_path / "home" / "updates.json"
    if before is not None:
        store.write_json(path, before)
    for again in (said, []):        # once
        a, lines = app.App.__new__(app.App), []
        a.settings, a.unsaid, a.installer = {}, [], SimpleNamespace(tick=lambda: None)
        a.pet = SimpleNamespace(announce=lambda line, keep: lines.append(line))
        a.updates = Updates(lambda fn: None, path=path, find=dict, ask=lambda app: "", clock=lambda: 0.0)
        a.look_for_updates()
        assert len(lines) == len(again) and all(line.title.endswith(end) for line, end in zip(lines, again))
        assert store.read_json(path)["ran"] == __version__


def test_an_older_settings_file_is_enough_to_know_that_it_is_an_update(tmp_path):
    store.write_json(tmp_path / "settings.json", {"pet": "Coco"})        # 0.12.0 had no updates.json
    assert Updates(lambda fn: None, path=tmp_path / "updates.json", find=dict).installed_by_hand()


def test_the_news_about_this_version_fits_the_card():
    line = updates.hello("0.14.0", ("#000000", "#ffffff"))
    assert line.title == "Peddy 0.14.0으로 업데이트했어요" and line.opens == PEDDY.page
    assert all(len(text) <= 17 for lines in whatsnew.NEW.values() for text in lines) and max(map(len, whatsnew.NEW.values())) <= 3
    assert all(number(version) for version in whatsnew.NEW)
    plain = updates.hello("0.14.1", ("#000000", "#ffffff"))
    assert (plain.title, plain.text, plain.opens) == ("Peddy를 업데이트했어요", "이제 0.14.1이에요", "")


def test_it_waits_for_a_hidden_pet(make):
    a = app.App.__new__(app.App)
    a.settings, a.pet, said = {}, None, []
    a.updates = u = make({"Peddy": "0.12.0"}, {"Peddy": "0.13.0"})
    a.unsaid, a.installer = [], SimpleNamespace(tick=lambda: None)
    make.wait(u, 60)
    a.look_for_updates()
    a.pet = type("Pet", (), {"announce": lambda self, line, keep: said.append(line)})()
    a.look_for_updates()
    a.look_for_updates()
    assert len(said) == 1


def test_the_packed_app_has_the_pictures():
    root = Path(app.__file__).parent.parent
    assert "'peddy' / 'apps'" in (root / "packaging" / "build.py").read_text("utf-8")
    for a in APPS:
        if a.picture:
            with Image.open(updates.PICTURES / a.picture) as img:
                assert img.width == img.height
