import json
from datetime import datetime, timedelta, timezone

import pytest

from peddy import sources
from peddy.sources import Item
from peddy.sources.ai_battery import AIBattery
from peddy.sources.clock import Clock, hour_name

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


def states(write, gemini="off", ag="off", claude="off", **ago):
    write("ai-battery-status.json", {"at": at(**ago or {"minutes": 1}), "quotas": {"gemini": gemini, "ag": ag, "claude": claude}})


def test_only_what_ai_battery_calls_connected(folder):
    path, write = folder
    titles = lambda: [t for t, _, _ in said(path)]
    states(write)
    assert titles() == []                       # though the readings of before are still there
    states(write, claude="on")
    assert titles() == ["Claude (구독)"]
    states(write, gemini="on", claude="on")
    assert titles() == ["Gemini", "Claude (구독)"]
    states(write, "on", "on", "on")
    assert titles() == ["Gemini", "Antigravity Claude·GPT", "Claude (구독)"]
    write("ai-battery.json", {"hide": ["gemini"]})
    assert titles() == ["Antigravity Claude·GPT", "Claude (구독)"]


def test_a_sign_in_that_ran_out_is_said_and_does_not_slow_the_pet(folder):
    path, write = folder
    source = AIBattery(path)
    source.news(NOW)
    states(write, claude="login")
    item = source.read(NOW)[-1]
    assert (item.title, item.lines, item.energy) == ("Claude (구독)", ("다시 로그인이 필요해요",), None)
    assert (item.gauge, item.mark) == ((None, None), "!")
    write("claude-usage.json", {"at": at(minutes=1), "windows": [window("5h", 0.1, hours=2)]})
    assert source.news(NOW) == []


def test_connected_but_not_read_yet(folder):
    path, write = folder
    write("claude-usage.json", {})
    states(write, claude="on")
    assert said(path) == [("Claude (구독)", ("아직 읽은 값이 없어요",), None)]


def test_states_that_nobody_keeps_any_more_do_not_count(folder):
    path, write = folder
    states(write, minutes=24)                   # Claude was read 21 minutes later: by an older AI Battery
    assert [t for t, _, _ in said(path)] == ["Claude (구독)"]


@pytest.mark.parametrize("broken", ["{half", [], {}, {"quotas": []}, {"at": "x", "quotas": {"claude": "off"}},
                                    {"at": None, "quotas": None}])
def test_without_readable_states_it_goes_by_the_values(folder, broken):
    path, write = folder
    before = said(path)
    write("ai-battery-status.json", broken)
    assert len(before) == 3 and said(path) == before


def test_nothing_saved_or_a_broken_file(tmp_path):
    (tmp_path / "claude-usage.json").write_text("{half", "utf-8")
    assert said(tmp_path) == [] == said(tmp_path / "no such folder")


def test_a_quota_comes_once_it_has_a_value_and_goes_with_it(tmp_path):
    source, path = AIBattery(tmp_path), tmp_path / "claude-usage.json"
    titles = lambda: [i.title for i in source.read(NOW)]
    assert titles() == [] == source.news(NOW)
    path.write_text(json.dumps({"at": at(minutes=1), "windows": []}), "utf-8")
    assert titles() == []
    path.write_text(json.dumps({"at": at(minutes=1), "windows": [window("5h", 0.42, hours=2)]}), "utf-8")
    assert titles() == ["Claude (구독)"]     # and not Gemini, which still has none
    assert source.news(NOW) == []            # the first value is not a change
    path.unlink()
    assert titles() == []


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


def test_the_clock():
    assert Clock().read(datetime(2026, 12, 23, 15, 5))[0].lines == ("12월 23일 수요일 오후 3:05",)
    assert [hour_name(h) for h in (0, 9, 12, 23)] == ["밤 12시", "오전 9시", "낮 12시", "오후 11시"]


def test_usage_is_news_only_when_it_changes_or_is_soon_full_again(tmp_path):
    source = AIBattery(tmp_path)

    def at(minute, five, week=0.8):
        now = datetime(2026, 12, 23, 10, minute, tzinfo=timezone.utc)
        (tmp_path / "claude-usage.json").write_text(json.dumps({"at": now.isoformat(), "windows": [
            {"window": "5h", "remaining": five, "resets_at": "2026-12-23T10:40:00Z"},
            {"window": "weekly", "remaining": week, "resets_at": "2026-12-27T10:40:00Z"}]}), "utf-8")
        return [line for item in source.news(now) for line in item.lines]
    assert at(0, 0.5) == []                 # the first reading
    assert at(1, 0.5) == [] and at(2, 0.501) == []
    assert at(3, 0.49) == ["5시간 49% 남음 · 37분 뒤 초기화"]
    assert at(29, 0.49) == []
    assert at(31, 0.49) == ["5시간 49% 남음 · 9분 뒤 초기화"]
    assert at(32, 0.49) == []
    assert at(41, 0.49) == ["5시간 100% 남음"]   # full again
    assert at(42, 0.49) == []


def test_each_quota_has_a_ring_and_a_bar(folder):
    path, write = folder
    assert [i.gauge for i in AIBattery(path).read(NOW)] == [(0.9, 0.97), (1.0, None), (0.42, 0.8)]
    write("claude-usage.json", {})
    assert [i.title for i in AIBattery(path).read(NOW)] == ["Gemini", "Antigravity Claude·GPT"]
