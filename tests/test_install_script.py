"""How install.ps1 puts the new folder in the place of the old one, with its own functions and a file that something holds, like an
antivirus does. Only Windows holds on to a folder for that."""
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="on others a file in use can be moved")
SCRIPT = Path(__file__).parent.parent / "packaging" / "install.ps1"
# the functions alone: the rest of the script would install
SWITCH = r"""
$ErrorActionPreference = 'Stop'
$tree = [Management.Automation.Language.Parser]::ParseFile($env:T_SCRIPT, [ref]$null, [ref]$null)
$tree.FindAll({ $args[0] -is [Management.Automation.Language.FunctionDefinitionAst] }, $false) | ForEach-Object { . ([scriptblock]::Create($_.Extent.Text)) }
New-Item -ItemType File "$env:T_ROOT\ready" | Out-Null
try { Switch-Folder "$env:T_ROOT\Peddy" "$env:T_ROOT\Peddy.new" "$env:T_ROOT\Peddy.old" } catch { [Console]::Error.WriteLine($_); exit 1 }
"""


@pytest.fixture
def switch(tmp_path):
    """switch(file, seconds) -> exit code, and which folders there are with the version in them. None: held until the end."""
    for folder, version in (("Peddy", "old"), ("Peddy.new", "new")):
        (tmp_path / folder / "_internal").mkdir(parents=True)
        (tmp_path / folder / "_internal" / "a.dll").write_text(version)

    def run(held: str | None, seconds: float | None = None):
        file = (tmp_path / held).open("rb") if held else None

        def let_go():
            while not (tmp_path / "ready").exists():
                time.sleep(0.02)
            time.sleep(seconds)
            file.close()
        thread = threading.Thread(target=let_go, daemon=True)
        if file and seconds is not None:
            thread.start()
        try:
            powershell = Path(os.environ["SystemRoot"]) / "System32" / "WindowsPowerShell" / "v1.0" / "powershell.exe"
            code = subprocess.run([str(powershell), "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", SWITCH], timeout=60,
                                  env={**os.environ, "T_SCRIPT": str(SCRIPT), "T_ROOT": str(tmp_path)}).returncode
        finally:
            if file:
                file.close()
        return code, {p.name: (p / "_internal" / "a.dll").read_text() for p in tmp_path.iterdir() if p.is_dir()}
    return run


CHANGED, AS_IT_WAS = {"Peddy": "new", "Peddy.old": "old"}, {"Peddy": "old", "Peddy.new": "new"}
OLD, NEW = "Peddy/_internal/a.dll", "Peddy.new/_internal/a.dll"


def test_nothing_is_held(switch):
    assert switch(None) == (0, CHANGED)


@pytest.mark.parametrize("held", [OLD, NEW])
@pytest.mark.parametrize("seconds", [1.5, 3])
def test_a_file_that_is_held_for_a_moment(switch, held, seconds):
    assert switch(held, seconds) == (0, CHANGED)


@pytest.mark.parametrize("held", [OLD, NEW])
def test_a_file_that_stays_held_leaves_the_old_version(switch, held):
    assert switch(held) == (1, AS_IT_WAS)
