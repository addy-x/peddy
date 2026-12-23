"""Claude's answers in Claude Code. It keeps each conversation in ~/.claude/projects/<folder>/<session>.jsonl and adds
a line for every message; this reads what was added, and nothing else. Nothing is written or sent anywhere."""
from __future__ import annotations

import json
import re
from pathlib import Path

from .base import Item

COLOUR = ("#b9502b", "#e8855f")
# the Claude app from the Store; if it runs already, this brings it to the front
CLAUDE = r"shell:AppsFolder\Claude_pzs8sxrjxfjjc!Claude"
LONGEST = 600            # letters of an answer that are shown
MOST = 4 * 1024 * 1024   # bytes read at once; what is older is skipped


RULE = re.compile(r"\s*\|?\s*:?-+:?\s*(\|\s*:?-+:?\s*)*\|?\s*")   # the line under the head of a table


def tables(text: str) -> str:
    """Rows of Markdown tables become lines with a tab between two cells."""
    lines, out, inside = text.split("\n"), [], False
    for n, line in enumerate(lines):
        below = lines[n + 1] if n + 1 < len(lines) else ""
        head = not inside and "|" in line and "|" in below and RULE.fullmatch(below)
        if inside and "|" in line and RULE.fullmatch(line):
            continue
        inside = bool(head) or inside and "|" in line
        if inside:
            cells = re.split(r"(?<!\\)\|", re.sub(r"^\||(?<!\\)\|$", "", line.strip()))
            line = "\t".join(c.strip().replace("\\|", "|") or "–" for c in cells)
        out.append(line)
    return "\n".join(out)


def readable(text: str) -> str:
    """An answer without Markdown and code; see `tables`."""
    text = tables(re.sub(r"```.*?(```|$)", " ", text, flags=re.S))
    text = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"^\s*(#+|[-*>]|\d+\.)\s+", "", text, flags=re.M)
    return re.sub(r"\s*\n\s*", "\n", re.sub(r"[*`]|__", "", text)).strip()


def plain(text: str) -> str:
    """Its beginning on one line."""
    text = re.sub(r"(\t[^\n]*)\n(?=[^\n]*\t)", r"\1 / ", readable(text)).replace("\t", " · ")   # / between two rows
    text = " ".join(text.split())
    return text if len(text) <= LONGEST else text[:LONGEST].rsplit(" ", 1)[0] + "…"


def answer(line: bytes) -> Item | None:
    """The Item for a line of the file, if Claude says something in it: the answer, or a word while it works."""
    if b'"assistant"' not in line:
        return None
    try:
        entry = json.loads(line)
    except ValueError:
        return None
    message = entry.get("message") if isinstance(entry, dict) else None
    if not isinstance(message, dict) or entry.get("type") != "assistant" or entry.get("isSidechain") \
            or not isinstance(message.get("content"), list):
        return None
    said = "\n".join(b.get("text") or "" for b in message["content"] if isinstance(b, dict) and b.get("type") == "text")
    text = plain(said)
    folder = re.split(r"[\\/]", str(entry.get("cwd") or "").rstrip("\\/"))[-1]
    return Item("Claude" + (f" · {folder}" if folder else ""), (text,), None, COLOUR, opens=CLAUDE, full=readable(said)) if text else None


class ClaudeAnswers:
    name = "Claude 답변"

    def __init__(self, folder: Path | None = None) -> None:
        self.folder = folder or Path.home() / ".claude" / "projects"
        self.read_to: dict[Path, int] | None = None   # how far each file has been read

    def news(self) -> list[Item]:
        sizes = {}
        for f in self.folder.glob("*/*.jsonl"):
            try:
                sizes[f] = f.stat().st_size
            except OSError:
                pass  # just deleted
        if self.read_to is None:
            self.read_to = sizes
            return []
        found = []
        for f, size in sizes.items():
            start = self.read_to.get(f, 0)
            if size <= start:
                self.read_to[f] = size
                continue
            start = max(start, size - MOST)
            with f.open("rb") as file:
                file.seek(start)
                new = file.read(size - start)
            whole = new.rfind(b"\n") + 1       # the last line may still be being written
            self.read_to[f] = start + whole
            found += [item for item in map(answer, new[:whole].splitlines()) if item]
        return found
