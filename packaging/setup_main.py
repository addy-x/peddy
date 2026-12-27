"""Where Peddy-Setup.exe starts: it unpacks the app it carries and installs it with install.ps1.

  Peddy-Setup.exe               asks whether to install it, and its outfits too, installs, and asks whether to start it
  Peddy-Setup.exe /S            only installs, with the outfits, without asking (exit code 0: done, anything else: not)
  Peddy-Setup.exe /NoOutfits    leaves the outfits out, which are most of its size; also with /S
  Peddy-Setup.exe /Update       how Peddy replaces itself (peddy/installer.py): like /S, but whether it has outfits and starts
                                with Windows stays as it was, and Peddy is started again, the old one if it did not work
"""
import ctypes
import os
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

from peddy import __version__

NAME = "Peddy"
HERE = Path(getattr(sys, "_MEIPASS", Path(__file__).parent))
TARGET = Path(os.environ["LOCALAPPDATA"]) / "Programs" / NAME
SYSTEM = Path(os.environ["SystemRoot"])
OK_CANCEL, YES_NO_CANCEL, YES_NO, ERROR, QUESTION, INFO, FOREGROUND = 0x1, 0x3, 0x4, 0x10, 0x20, 0x40, 0x10000
PRESSED_OK, PRESSED_YES, PRESSED_NO = 1, 6, 7
WORN = TARGET / "_internal" / "peddy" / "frames" / "outfits"
OUTFITS = "peddy/frames/outfits/"       # in the payload; without this folder the app leaves out its menu of outfits


def ask(text: str, kind: int) -> int:
    return ctypes.windll.user32.MessageBoxW(None, text, f"{NAME} {__version__} 설치", kind | FOREGROUND)


def files(payload: zipfile.ZipFile, outfits: bool) -> list[zipfile.ZipInfo]:
    return [i for i in payload.infolist() if outfits or OUTFITS not in i.filename]


def size(payload: zipfile.ZipFile, outfits: bool) -> str:
    """How much of the disk the app takes, counted from what is in the payload."""
    return f"약 {round(sum(i.file_size for i in files(payload, outfits)) / 2**20)}MB"


def wants_outfits(payload: zipfile.ZipFile) -> bool | None:
    """None: rather not install at all."""
    pressed = ask("달마다 갈아입는 옷도 설치할까요?\n\n"
                  f"예: 옷까지 설치 ({size(payload, True)})\n"
                  f"아니요: 옷 없이 설치 ({size(payload, False)})\n\n"
                  "옷 없이 설치하면 펫이 늘 원래 모습이에요. 나중에 다시 설치하면 바꿀 수 있어요.", YES_NO_CANCEL | QUESTION)
    return {PRESSED_YES: True, PRESSED_NO: False}.get(pressed)


def install(source: str, *more: str) -> "subprocess.CompletedProcess[bytes]":
    return subprocess.run(
        [str(SYSTEM / "System32" / "WindowsPowerShell" / "v1.0" / "powershell.exe"), "-NoProfile",
         "-ExecutionPolicy", "Bypass", "-File", str(HERE / "install.ps1"), "-Source", source, *more],
        capture_output=True, stdin=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW)


def unpack_and_install(payload: zipfile.ZipFile, outfits: bool, *more: str) -> "subprocess.CompletedProcess[bytes]":
    ctypes.windll.kernel32.SetDllDirectoryW(None)   # or PowerShell would look for DLLs in this file's own folder
    with tempfile.TemporaryDirectory(prefix="setup-", ignore_cleanup_errors=True) as folder:
        with payload:
            payload.extractall(folder, files(payload, outfits))
        return install(folder, *more)


def start() -> None:
    subprocess.Popen([str(SYSTEM / "explorer.exe"), str(TARGET / f"{NAME}.exe")])   # not as a child of this setup


def update() -> int:
    """Without any window, also when something goes wrong: Peddy tells about it once it is back."""
    try:
        had = not TARGET.is_dir() or WORN.is_dir()
        return unpack_and_install(zipfile.ZipFile(HERE / "payload.zip"), had, "-Update").returncode
    except Exception:  # noqa: BLE001 - a full disk, a file that is held: what was there is still there
        return 1
    finally:
        if (TARGET / f"{NAME}.exe").is_file():
            start()


def main() -> int:
    given = {a.lower() for a in sys.argv[1:]}
    if "/update" in given:
        return update()
    quiet, outfits = bool(given & {"/s", "/silent"}), "/nooutfits" not in given
    if not quiet and ask(f"{NAME} {__version__}을 설치할까요? 10초쯤 걸려요.\n\n설치 위치: {TARGET}\n"
                         "켜져 있으면 끄고 바꿔요. 쓰던 설정은 그대로 남아요.\n"
                         "설치하면 Windows에 로그인할 때 저절로 켜져요. 트레이 메뉴에서 끌 수 있어요.",
                         OK_CANCEL | INFO) != PRESSED_OK:
        return 1
    payload = zipfile.ZipFile(HERE / "payload.zip")
    if not quiet and outfits:
        outfits = wants_outfits(payload)
        if outfits is None:
            return 1
    done = unpack_and_install(payload, outfits)
    if quiet:
        return done.returncode
    if done.returncode:
        ask("설치하지 못했어요.\n\n" + done.stderr.decode("mbcs", "replace").strip()[:600], ERROR)
        return done.returncode
    if ask(f"설치가 끝났어요. 시작 메뉴에서 '{NAME}'로 찾을 수 있어요.\n\n지금 켤까요?", YES_NO | INFO) == PRESSED_YES:
        start()
    return 0


if __name__ == "__main__":
    sys.exit(main())
