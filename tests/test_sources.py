import json
from datetime import datetime, timedelta, timezone

import pytest

from peddy import sources
from peddy.sources import Item
from peddy.sources.ai_battery import AIBattery

NOW = datetime(2026, 12, 23, 1, 0, tzinfo=timezone.utc)


def at(**ago):
    return (NOW - timedelta(**ago)).isoformat()


def window(name, remaining, **ahead):
    return {"window": name, "remaining": remaining, "resets_at": (NOW + timedelta(**ahead)).isoformat() if ahead else None}


@pytest.fixture
def folder(tmp_path):
    def write(name, data):
        (tmp_path / name).write_text(data if isinstance(data, str) else json.dumps(data), "utf-8")
    write("claude-usage.json", {"at": at(minutes=3), "plan": "pro", "windows": [
        window("5h", 0.42, hours=2, minutes=5), window("weekly", 0.8, days=3, hours=4)]})
    write("jam-usage.json", {"at": at(days=2), "groups": [
        {"name": "Gemini Models", "windows": [window("weekly", 0.97, days=1), window("5h", 0.9, minutes=7)]},
        {"name": "Claude and GPT models", "windows": [window("5h", 1)]}]})
    return tmp_path, write


def said(folder):
    return [(i.title, i.lines, i.energy) for i in AIBattery(folder).read(NOW)]


def test_what_is_left_and_when_it_resets(folder):
    assert said(folder[0]) == [
        ("Gemini", ("5시간 90% 남음 · 7분 뒤 초기화", "주간 97% 남음 · 1일 0시간 뒤 초기화"), 0.9),
        ("Antigravity Claude·GPT", ("5시간 100% 남음",), 1.0),
        ("Claude (구독)", ("5시간 42% 남음 · 2시간 5분 뒤 초기화", "주간 80% 남음 · 3일 4시간 뒤 초기화"), 0.42)]


def test_only_an_old_claude_reading_is_called_old(folder):
    path, write = folder
    write("claude-usage.json", {"at": at(minutes=21), "windows": [window("5h", 0.4, hours=1)]})
    assert [t for t, _, _ in said(path)] == ["Gemini", "Antigravity Claude·GPT", "Claude (구독) · 오래된 값"]


def test_a_window_that_was_reset_since_is_full(folder):
    path, write = folder
    write("claude-usage.json", {"at": at(minutes=1), "windows": [window("5h", 0, minutes=-1)]})
    assert said(path)[-1][1:] == (("5시간 100% 남음",), 1.0)


def test_a_ring_hidden_in_ai_battery_is_left_out(folder):
    path, write = folder
    write("ai-battery.json", {"hide": ["ag", "claude"]})
    assert [t for t, _, _ in said(path)] == ["Gemini"]


def test_nothing_saved_or_a_broken_file(tmp_path):
    (tmp_path / "claude-usage.json").write_text("{half", "utf-8")
    nothing = ("아직 읽은 값이 없어요",)
    assert said(tmp_path) == [("Gemini", nothing, None), ("Claude (구독)", nothing, None)]


def test_reading_changes_nothing(folder):
    path = folder[0]
    before = {f.name: (f.read_bytes(), f.stat().st_mtime_ns) for f in path.iterdir()}
    AIBattery(path).read()
    assert {f.name: (f.read_bytes(), f.stat().st_mtime_ns) for f in path.iterdir()} == before


def test_a_source_that_fails_does_not_stop_the_others():
    class Bad:
        name = "Bad"

        def read(self):
            raise KeyError("x")

    class Good:
        name = "Good"

        def read(self):
            return [Item("Good", ("hello",), 0.5)]
    assert [(i.title, i.lines) for i in sources.read_all((Bad(), Good()))] == [
        ("Bad", ("값을 읽지 못했어요",)), ("Good", ("hello",))]
