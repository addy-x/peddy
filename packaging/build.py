"""Build dist/Peddy/Peddy.exe with PyInstaller.

  .venv/Scripts/python.exe -m pip install -r requirements.txt pyinstaller
  .venv/Scripts/python.exe packaging/build.py
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import PyInstaller.__main__  # noqa: E402

from peddy import __version__, art  # noqa: E402

NAME = "Peddy"
BUILD = ROOT / "build"

VERSION_INFO = """VSVersionInfo(
  ffi=FixedFileInfo(filevers={t}, prodvers={t}, mask=0x3f, flags=0, OS=0x40004, fileType=1, subtype=0, date=(0, 0)),
  kids=[StringFileInfo([StringTable('041204B0', [
          StringStruct('FileDescription', '{n}'), StringStruct('ProductName', '{n}'),
          StringStruct('OriginalFilename', '{n}.exe'),
          StringStruct('FileVersion', '{v}'), StringStruct('ProductVersion', '{v}')])]),
        VarFileInfo([VarStruct('Translation', [0x412, 1200])])])
"""


def main() -> None:
    BUILD.mkdir(exist_ok=True)
    # the default pet; Pillow makes the smaller sizes from it
    icon = BUILD / "peddy.ico"
    art.icon(art.catalog((art.BUILT_IN,))[art.DEFAULT], 256).save(
        icon, sizes=[(n, n) for n in (16, 20, 24, 32, 48, 64, 128, 256)])
    info = BUILD / "version.txt"
    parts = tuple(map(int, __version__.split("."))) + (0,)
    info.write_text(VERSION_INFO.format(t=parts, n=NAME, v=__version__), encoding="utf-8")
    PyInstaller.__main__.run([
        str(ROOT / "peddy" / "__main__.py"), "--name", NAME, "--noconfirm", "--clean",
        "--onedir", "--windowed", "--icon", str(icon), "--version-file", str(info),
        "--paths", str(ROOT), "--hidden-import", "pystray._win32",
        "--add-data", f"{ROOT / 'peddy' / 'pets'}{os.pathsep}peddy/pets",
        "--add-data", f"{ROOT / 'peddy' / 'frames'}{os.pathsep}peddy/frames",
        "--distpath", str(ROOT / "dist"), "--workpath", str(BUILD), "--specpath", str(BUILD),
    ])


if __name__ == "__main__":
    main()
