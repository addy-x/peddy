"""Tries out "업데이트" on this computer without a release: an older test build asks this script in place of GitHub.

  .venv/Scripts/python.exe packaging/try_update.py build            build/try/old (0.13.1, asks this script) and
                                                                    build/try/new (0.14.0, as it would be released)
  .venv/Scripts/python.exe packaging/try_update.py serve            stands in for GitHub until Ctrl+C
  .venv/Scripts/python.exe packaging/try_update.py serve --wrong    gives another SHA-256: nothing may be installed

The files of the project stay as they are: each build is made from a copy. How to go on: docs/기록-cloud.md.
"""
import hashlib
import json
import re
import shutil
import subprocess
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TRY = ROOT / "build" / "try"
OLD, NEW = "0.13.1", "0.14.0"
PORT = 8765
HERE = f"http://127.0.0.1:{PORT}"
NOT_COPIED = shutil.ignore_patterns(".git", ".venv", "build", "dist", "docs", "tests", "__pycache__", ".pytest_cache")


def change(file: Path, name: str, value: str) -> None:
    text, n = re.subn(rf"^{name} = .*$", f'{name} = "{value}"', file.read_text("utf-8"), flags=re.MULTILINE)
    if n != 1:
        raise SystemExit(f"{name} is not in {file}")
    file.write_text(text, "utf-8")


def copy(folder: Path, version: str, ask_here: bool) -> None:
    shutil.rmtree(folder, ignore_errors=True)
    shutil.copytree(ROOT, folder, ignore=NOT_COPIED)
    change(folder / "peddy" / "__init__.py", "__version__", version)
    if ask_here:
        change(folder / "peddy" / "updates.py", "API", f"{HERE}/api")
        change(folder / "peddy" / "installer.py", "FILES", HERE)


def build() -> None:
    """One after the other and with a low priority, so that the computer can still be used."""
    for name, version in (("old", OLD), ("new", NEW)):
        copy(TRY / name, version, name == "old")
        subprocess.run([sys.executable, str(TRY / name / "packaging" / "build.py")], cwd=TRY / name, check=True,
                       creationflags=getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0))
        print(f"{version}: {TRY / name / 'dist' / 'Peddy-Setup.exe'}")


def server(zipped: Path, wrong: bool = False, port: int = PORT) -> ThreadingHTTPServer:
    body = zipped.read_bytes()
    sha = "0" * 64 if wrong else hashlib.sha256(body).hexdigest()
    release = json.dumps({"tag_name": f"v{NEW}", "assets": [
        {"name": zipped.name, "size": len(body), "digest": f"sha256:{sha}"}]}).encode()
    answers = {"/api/peddy/releases/latest": release, f"/peddy/releases/download/v{NEW}/{zipped.name}": body}

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            answer = answers.get(self.path)     # the other apps have no release here
            self.send_response(404 if answer is None else 200)
            self.send_header("Content-Length", str(len(answer or b"")))
            self.end_headers()
            self.wfile.write(answer or b"")
    return ThreadingHTTPServer(("127.0.0.1", port), Handler)


def main() -> None:
    if sys.argv[1:] == ["build"]:
        build()
    elif sys.argv[1:] in (["serve"], ["serve", "--wrong"]):
        s = server(TRY / "new" / "dist" / "Peddy-Setup.zip", "--wrong" in sys.argv)
        print(f"{HERE}: {NEW}. Ctrl+C ends it.")
        try:
            s.serve_forever()
        except KeyboardInterrupt:
            pass
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main()
