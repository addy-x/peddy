"""Whichever Python builds it, the setup file gets every licence."""
import importlib.util
import sys
import types
from pathlib import Path, PurePosixPath

import pytest

PACKAGING = Path(__file__).parent.parent / "packaging"
spec = importlib.util.spec_from_file_location("python_licenses", PACKAGING / "licenses.py")
licenses = importlib.util.module_from_spec(spec)
spec.loader.exec_module(licenses)

FILES = ["Python-LICENSE.txt", "Python-included-software.txt", "Tcl-Tk-license.terms.txt"]
PAGE = """<html><body><div class="related">Navigation</div><div class="document"><div class="body" role="main">
<section><h1>History and License<a class="headerlink" href="#x">¶</a></h1><h3>OpenSSL<a class="headerlink" href="#y">¶</a></h3>
<p>The modules use the <em>OpenSSL</em>
library &amp; more:</p><div class="highlight"><pre><span></span>Copyright (C) 1998  A
  * &quot;as is&quot;

    indented
</pre></div><table><tr><td>2.0</td><td>yes</td></tr></table></section></div></div><div class="footer">Sphinx</div></body></html>"""


@pytest.fixture
def python(tmp_path, monkeypatch):
    """A Python 3.13 with Tk 8.6 that has nothing yet."""
    monkeypatch.setattr(licenses, "BASE", tmp_path / "python")
    monkeypatch.setattr(licenses, "STDLIB", tmp_path / "python" / "Lib")
    monkeypatch.setattr(licenses, "PYTHON", "3.13")
    monkeypatch.setattr(licenses, "tk_version", lambda: "8.6")
    (tmp_path / "out").mkdir()

    def put(path, text):
        (tmp_path / "python" / path).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / "python" / path).write_text(text, "utf-8")
    put.collect = lambda: (licenses.collect(tmp_path / "out"),
                           {f: (tmp_path / "out" / f).read_text("utf-8") for f in FILES})
    return put


def test_what_this_python_has_is_taken(python):
    python("LICENSE.txt", "PYTHON SOFTWARE FOUNDATION LICENSE VERSION 2, mine")
    python("Doc/html/_sources/license.rst.txt", "OpenSSL, from the source")
    python("Doc/html/license.html", PAGE)
    python("tcl/tk8.6/license.terms", "the Regents of the University, mine")
    notes, got = python.collect()
    assert notes == [] and list(got.values()) == ["PYTHON SOFTWARE FOUNDATION LICENSE VERSION 2, mine", "OpenSSL, from the source",
                                                  "the Regents of the University, mine"]


def test_the_page_alone_will_do(python):
    """As with the Python 3.13.3 of python.org."""
    python("Doc/html/license.html", PAGE)
    notes, got = python.collect()
    text = got["Python-included-software.txt"]
    assert notes == [] and "The modules use the OpenSSL library & more:" in text
    assert 'Copyright (C) 1998  A\n  * "as is"' in text and "\n    indented\n" in text and "2.0  yes" in text
    assert not any(word in text for word in ("Navigation", "Sphinx", "¶", "<"))


def test_a_python_without_any_of_them(python):
    notes, got = python.collect()
    assert "PYTHON SOFTWARE FOUNDATION" in got["Python-LICENSE.txt"] and "OpenSSL" in got["Python-included-software.txt"]
    assert got["Tcl-Tk-license.terms.txt"].startswith("This software is copyrighted by the Regents")
    exact = (PACKAGING / "licenses" / "python-included-3.13.txt").is_file()
    assert len(notes) == (0 if exact else 1) and got["Python-included-software.txt"].startswith("(This is the text of") != exact


@pytest.mark.parametrize("path", ["LICENSE.txt", "Doc/html/license.html"])
def test_an_empty_or_another_file_does_not_count(python, path):
    python(path, "<html>Not found</html>")
    assert "Not found" not in "".join(python.collect()[1].values())


@pytest.mark.parametrize("version, taken", [("3.12", "3.12"), ("3.13", "3.13"), ("3.20", "3.13"), ("3.9", "3.12"), ("3.12.4", "3.12")])
def test_the_nearest_copy(tmp_path, monkeypatch, version, taken):
    monkeypatch.setattr(licenses, "COPIES", tmp_path)
    for v in ("3.12", "3.13"):
        (tmp_path / f"python-{v}.txt").write_text(v)
        (tmp_path / f"python-included-{v}.txt").write_text(f"included {v}")
    assert licenses.copy("python", version) == (taken, taken)
    with pytest.raises(SystemExit):
        licenses.copy("tk", "8.6")


def test_a_copy_can_be_added(python, tmp_path, monkeypatch):
    monkeypatch.setattr(licenses, "COPIES", tmp_path)
    python("Doc/html/license.html", PAGE)
    licenses.keep()
    assert [p.name for p in tmp_path.glob("*.txt")] == ["python-included-3.13.txt"]
    assert "OpenSSL" in licenses.copy("python-included", "3.13")[0]


def test_this_python(tmp_path):
    pytest.importorskip("tkinter")
    licenses.collect(tmp_path)
    assert sorted(p.name for p in tmp_path.iterdir()) == FILES and all(p.stat().st_size > 1000 for p in tmp_path.iterdir())
    assert licenses.PYTHON == ".".join(map(str, sys.version_info[:2]))


@pytest.fixture
def build(tmp_path, monkeypatch):
    """packaging/build.py without PyInstaller, and with packages that have these files."""
    run = types.ModuleType("PyInstaller.__main__")
    monkeypatch.setitem(sys.modules, "PyInstaller", types.ModuleType("PyInstaller"))
    monkeypatch.setitem(sys.modules, "PyInstaller.__main__", run)
    sys.modules["PyInstaller"].__main__ = run
    monkeypatch.syspath_prepend(str(PACKAGING))
    spec = importlib.util.spec_from_file_location("peddy_build", PACKAGING / "build.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    files = {"pystray": ["COPYING", "COPYING.LGPL"], "pillow": ["LICENSE"], "six": ["LICENSE"], "pyinstaller": ["COPYING.txt"]}

    class File(PurePosixPath):
        def locate(self):
            path = tmp_path / "site" / self
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(str(self))
            return path
    monkeypatch.setattr(module.metadata, "files", lambda name: [File(f"{name}-1.dist-info/licenses/{f}") for f in files[name]] or None)
    module.of_packages = files
    return module


def test_the_whole_folder(build, tmp_path):
    build.licenses(tmp_path / "all")
    assert sorted(p.name for p in (tmp_path / "all").iterdir()) == sorted([
        *FILES, "LICENSE.txt", "THIRD_PARTY_NOTICES.md", "pystray-COPYING.txt", "pystray-COPYING.LGPL.txt", "Pillow-LICENSE.txt",
        "six-LICENSE.txt", "PyInstaller-COPYING.txt"])
    assert "pystray" in (tmp_path / "all" / "pystray-COPYING.LGPL.txt").read_text()
    build.licenses(tmp_path / "all")        # once more: a second build


def test_a_package_without_its_licence_says_what_to_do(build, tmp_path):
    build.of_packages["six"] = []
    with pytest.raises(SystemExit, match="six has no LICENSE.*pip install"):
        build.licenses(tmp_path / "all")
