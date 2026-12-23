import json

from peddy.sources.claude_code import CLAUDE, LONGEST, ClaudeAnswers, plain, readable


def said(text, stop="end_turn", **more):
    return json.dumps({"type": "assistant", "cwd": "D:\\10_My\\peddy", "message": {
        "stop_reason": stop, "content": [{"type": "text", "text": text}]}, **more}, ensure_ascii=False) + "\n"


def test_only_what_is_new(tmp_path):
    f = tmp_path / "p" / "s.jsonl"
    f.parent.mkdir()
    f.write_text(said("old"), "utf-8")
    source = ClaudeAnswers(tmp_path)
    assert source.news() == [] and source.news() == []

    def add(text):
        with f.open("a", encoding="utf-8", newline="") as file:
            file.write(text)
        return [(i.title, i.lines) for i in source.news()]
    assert add(said("helper", isSidechain=True) + "{broken\n") == []
    assert add(said("still working", "tool_use")) == [("Claude · peddy", ("still working",))]
    assert add(said("**다 됐어요.** `x`")) == [("Claude · peddy", ("다 됐어요. x",))]
    line = said("two parts")
    assert add(line[:40]) == []
    assert add(line[40:]) == [("Claude · peddy", ("two parts",))]


def test_a_new_conversation_is_read_from_its_start(tmp_path):
    source = ClaudeAnswers(tmp_path)
    source.news()
    (tmp_path / "p").mkdir()
    (tmp_path / "p" / "new.jsonl").write_text(said("hello"), "utf-8")
    assert [(i.lines, i.opens) for i in source.news()] == [(("hello",), CLAUDE)]


def test_no_claude_code(tmp_path):
    assert ClaudeAnswers(tmp_path / "missing").news() == []


def test_plain_text():
    assert plain("## 결과\n\n- [파일](a.py)을 고쳤어요\n```py\ncode\n```\n1. 끝") == "결과 파일을 고쳤어요 끝"
    assert readable("## 결과\n\n- **하나**\n- 둘") == "결과\n하나\n둘"
    long = plain("단어 " * LONGEST)
    assert len(long) <= LONGEST + 1 and long.endswith("…")
