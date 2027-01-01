"""Build dist/Peddy/Peddy.exe with PyInstaller, and dist/Peddy-Setup.exe (also as a zip), which installs it.

  .venv/Scripts/python.exe -m pip install -r requirements.txt pyinstaller
  .venv/Scripts/python.exe packaging/build.py
"""
import os
import shutil
import sys
import zipfile
from importlib import metadata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import licenses as python_licenses  # noqa: E402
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
    notes = licenses(BUILD / "licenses")        # first, since the rest takes minutes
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
        "--add-data", f"{ROOT / 'peddy' / 'apps'}{os.pathsep}peddy/apps",
        "--add-data", f"{ROOT / 'peddy' / 'emoticons'}{os.pathsep}peddy/emoticons",
        "--distpath", str(ROOT / "dist"), "--workpath", str(BUILD), "--specpath", str(BUILD),
    ])
    shutil.copytree(BUILD / "licenses", ROOT / "dist" / NAME / "licenses")
    setup_file(VERSION_INFO.format(t=parts, n="Peddy-Setup", v=__version__), icon)
    for note in notes:
        print(f"NOTE: {note}")


def licenses(folder: Path) -> list[str]:
    """The licence of this app and of everything packed with it. Returns what to tell at the end of the build."""
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True)
    for name in ("LICENSE", "THIRD_PARTY_NOTICES.md"):
        shutil.copyfile(ROOT / name, folder / (name if "." in name else f"{name}.txt"))
    for name, package, file in (("pystray-COPYING.txt", "pystray", "COPYING"),
                                ("pystray-COPYING.LGPL.txt", "pystray", "COPYING.LGPL"),
                                ("Pillow-LICENSE.txt", "pillow", "LICENSE"), ("six-LICENSE.txt", "six", "LICENSE"),
                                ("PyInstaller-COPYING.txt", "pyinstaller", "COPYING.txt")):
        found = [f.locate() for f in metadata.files(package) or () if f.name == file and ".dist-info" in str(f)]
        if not found:       # pip always puts it there
            raise SystemExit(f"{package} has no {file}. Install it with pip: python -m pip install --force-reinstall {package}")
        shutil.copyfile(found[0], folder / name)
    return python_licenses.collect(folder)


def setup_file(info_text: str, icon: Path) -> None:
    """dist/Peddy-Setup.exe: the app and install.ps1 in one file, and the same in a zip."""
    name = "Peddy-Setup"
    payload = shutil.make_archive(str(BUILD / "payload"), "zip", ROOT / "dist" / NAME)
    info = BUILD / "setup-version.txt"
    info.write_text(info_text, encoding="utf-8")
    PyInstaller.__main__.run([
        str(ROOT / "packaging" / "setup_main.py"), "--name", name, "--noconfirm", "--clean",
        "--onefile", "--windowed", "--icon", str(icon), "--version-file", str(info), "--paths", str(ROOT),
        "--add-data", f"{payload}{os.pathsep}.", "--add-data", f"{ROOT / 'packaging' / 'install.ps1'}{os.pathsep}.",
        "--distpath", str(ROOT / "dist"), "--workpath", str(BUILD), "--specpath", str(BUILD),
    ])
    with zipfile.ZipFile(ROOT / "dist" / f"{name}.zip", "w", zipfile.ZIP_DEFLATED) as z:
        z.write(ROOT / "dist" / f"{name}.exe", f"{name}.exe")


if __name__ == "__main__":
    main()
