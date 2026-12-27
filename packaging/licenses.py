"""The licence texts of Python and Tcl/Tk for the setup file, whichever Python builds it.

They are looked for in the Python that runs this, since that is the one that gets packed. Not every Python has them all: its
installer can leave out the documentation, and newer ones have it without the sources. Then a copy in packaging/licenses is
taken: that of the same version, or else the nearest one, and it says so.

  python packaging/licenses.py      adds copies of what this Python has to packaging/licenses
"""
import re
import sys
import sysconfig
from html.parser import HTMLParser
from pathlib import Path

COPIES = Path(__file__).resolve().parent / "licenses"
BASE = Path(sys.base_prefix)
STDLIB = Path(sysconfig.get_path("stdlib"))
PYTHON = "{}.{}".format(*sys.version_info)
BLOCKS = {"p", "div", "h1", "h2", "h3", "h4", "li", "tr", "section", "dt", "dd", "pre", "table", "ul", "ol"}


class _Page(HTMLParser):
    """The text of a page of Python's documentation, without what is around it."""

    def __init__(self) -> None:
        super().__init__()
        self.out: list[str] = []
        self.depth = self.pre = self.link = 0       # inside the main <div>, <pre>, and the sign behind a heading

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "div" and (self.depth or attrs.get("role") == "main"):
            self.depth += 1
        if not self.depth:
            return
        if tag == "a" and "headerlink" in (attrs.get("class") or ""):
            self.link = 1
        if tag in BLOCKS and not self.pre:
            self.out.append("\n\n" if tag != "tr" else "\n")
        elif tag in ("td", "th", "br") and not self.pre:
            self.out.append("\n" if tag == "br" else "  ")
        self.pre += tag == "pre"

    def handle_endtag(self, tag):
        if not self.depth:
            return
        if tag == "pre":
            self.pre -= 1
            self.out.append("\n\n")
        elif tag == "a":
            self.link = 0
        elif tag in BLOCKS and not self.pre:
            self.out.append("\n")
        self.depth -= tag == "div"

    def handle_data(self, data):
        if self.depth and not self.link:
            self.out.append(data if self.pre else re.sub(r"\s+", " ", data))


def plain(html: str) -> str:
    page = _Page()
    page.feed(html)
    page.close()
    return re.sub(r"\n\s*\n+", "\n\n", "".join(page.out)).strip() + "\n"


def read(path: Path) -> str:
    text = path.read_text("utf-8", errors="replace")
    return plain(text) if path.suffix == ".html" else text


def tk_version() -> str:
    import tkinter
    return str(tkinter.TkVersion)


def wanted(tk: str) -> dict[str, tuple[str, str, str, list[Path]]]:
    """Name in the setup file -> name of the copies, version, a word that has to be in it, and where it may be."""
    doc = BASE / "Doc" / "html"
    return {
        "Python-LICENSE.txt": ("python", PYTHON, "PYTHON SOFTWARE FOUNDATION LICENSE", [
            BASE / "LICENSE.txt", STDLIB / "LICENSE.txt", BASE / "LICENSE_PYTHON.txt"]),
        "Python-included-software.txt": ("python-included", PYTHON, "OpenSSL", [
            doc / "_sources" / "license.rst.txt", doc / "license.html"]),
        "Tcl-Tk-license.terms.txt": ("tk", tk, "Regents of the University", [
            folder / f"tk{tk}" / "license.terms" for folder in (BASE / "tcl", BASE / "lib", BASE / "Library" / "lib")]),
    }


def here(places: list[Path], word: str) -> str | None:
    """The text from this Python. One that is empty or something else does not count."""
    for path in places:
        try:
            text = read(path)
        except OSError:
            continue
        if word.lower() in text.lower():
            return text
    return None


def number(version: str) -> tuple[int, ...]:
    return tuple(map(int, version.split(".")))


def copy(name: str, version: str) -> tuple[str, str]:
    """The kept text and its version: the same one, else the newest before it, else the oldest."""
    kept = {m[1]: p for p in COPIES.glob(f"{name}-*.txt") if (m := re.fullmatch(rf"{name}-(\d+(?:\.\d+)*)\.txt", p.name))}
    if not kept:
        raise SystemExit(f"There is no {name} licence in this Python or in {COPIES}.")
    before = [v for v in kept if number(v) <= number(version)]
    best = max(before, key=number) if before else min(kept, key=number)
    return kept[best].read_text("utf-8"), best


def collect(folder: Path) -> list[str]:
    """Writes them into `folder`. Returns what to tell at the end of the build."""
    notes = []
    for file, (name, version, word, places) in wanted(tk_version()).items():
        text = here(places, word)
        if text is None:
            text, of = copy(name, version)
            if of != version:
                what = "Tk" if name == "tk" else "Python"
                text = f"(This is the text of {what} {of}. The app is packed with {what} {version}.)\n\n{text}"
                notes.append(f"{file} is that of {what} {of}, not {version}. Before a release, build with a Python that has its "
                             "documentation, or add a copy: packaging/licenses/README.md")
        (folder / file).write_text(text, "utf-8")
    return notes


def keep() -> None:
    for file, (name, version, word, places) in wanted(tk_version()).items():
        text = here(places, word)
        if text is None:
            print(f"{file}: not in this Python")
        else:
            (COPIES / f"{name}-{version}.txt").write_text(text, "utf-8", newline="\n")
            print(f"{file}: packaging/licenses/{name}-{version}.txt")


if __name__ == "__main__":
    keep()
