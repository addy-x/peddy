"""Replaces an installed app with its newest version, after a press on "업데이트" and never by itself.

It takes the installer that the app's own release on GitHub has, and runs it only if its size and SHA-256 are the ones GitHub
gives for it; without those, or when anything goes wrong, nothing is run or the old version stays, and there is "다운로드".
All of it happens in one other thread, one app after the other, Peddy last: its own installer ends it and starts the new one.

~/.peddy/update/<repo>/ holds the download while it is needed. `undo.json` and `backup` in it are what AI Battery needs in case
its installer fails half way, since that removes the old one first; Memos' and Peddy's put the old one back themselves.
"""
from __future__ import annotations

import hashlib
import http.client
import json
import logging
import shutil
import subprocess
import threading
import time
import urllib.error
import urllib.request
import zipfile
from dataclasses import dataclass, field
from pathlib import Path

from . import store, updates, win
from .bubble import Line
from .updates import PEDDY, App, ending

log = logging.getLogger("peddy")

FILES = f"https://github.com/{updates.OWNER}"
CHUNK = 128 * 1024
LARGEST = 600 * 2**20           # bytes of a download
ROOM = 6                        # times the download: the zip, what is in it, that unpacked twice, and the new app
STALLED_S = 30                  # without a byte
SETUP_S = 600                   # an installer takes about ten seconds
TIDY_S = 60
OPEN = 2                        # what an installer returns if its app could not be closed, e.g. Memos with a text it cannot save
SAID = ("#0068d9", "#4da3ff")   # an update that is done
BAD = ("#d01f17", "#ff6961")
NO_NETWORK, NO_ROOM = "인터넷이 끊겼어요", "디스크에 자리가 부족해요"
NOT_SURE, NOT_INSTALLED = "파일을 확인하지 못했어요", "설치하지 못했어요"
NO_ANSWER = "GitHub가 답하지 않아요"


class Failed(Exception):
    """`page`: open where to get it, since trying again would not help. `keep`: the files are still in use."""

    def __init__(self, why: str, page: bool = False, keep: bool = False) -> None:
        super().__init__(why)
        self.why, self.page, self.keep = why, page, keep


class Cancelled(Exception):
    pass


class Later(Exception):
    """Others first."""


@dataclass
class Job:
    """What the bubble shows about an app. The other thread writes, the window's thread reads."""
    app: App
    phase: str = "wait"         # wait, load, install, open (it has to be closed first), done, failed
    part: float = 0.0           # of the download, 0 to 1
    why: str = ""
    version: str = ""
    was_on: bool = False
    vain: bool = False          # its installer said that it is open, but it did not look so
    setup: Path | None = None   # the checked installer
    sha256: str = ""            # of that
    cancel: threading.Event = field(default_factory=threading.Event)

    @property
    def active(self) -> bool:
        return self.phase != "failed"

    @property
    def text(self) -> str:
        return {"wait": "차례를 기다리는 중", "load": f"내려받는 중 {int(self.part * 100)}%", "install": "설치하는 중",
                "open": f"{self.app.name}를 닫으면 업데이트할게요", "done": "업데이트했어요", "failed": self.why}[self.phase]


@dataclass(frozen=True)
class Release:
    version: str
    tag: str
    size: int
    sha256: str


def release(app: App) -> Release:
    """The newest release and its installer, with what GitHub says about that file."""
    data = updates.newest(app)
    tag = data.get("tag_name")
    files = [a for a in data.get("assets") or [] if isinstance(a, dict) and a.get("name") == f"{app.setup}.zip"]
    size, digest = (files[0].get("size"), files[0].get("digest")) if len(files) == 1 else (None, None)
    digest = digest if isinstance(digest, str) else ""
    kind, _, sha = digest.partition(":")
    if updates.number(tag) is None or type(size) is not int or not 0 < size <= LARGEST or kind != "sha256" or \
            len(sha) != 64 or set(sha.lower()) - set("0123456789abcdef"):
        raise Failed(NOT_SURE, page=True)
    return Release(updates.tidy(tag), tag.strip(), size, sha.lower())


class _Redirects(urllib.request.HTTPRedirectHandler):
    """GitHub sends on to where it keeps the files. Never to an address without https."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if req.full_url.startswith("https:") and not newurl.startswith("https:"):
            raise urllib.error.URLError("not https")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def download(url: str, to: Path, wanted: Release, job: Job) -> None:
    """Into `to`, and only if it is what GitHub said."""
    got, sha = 0, hashlib.sha256()
    request = urllib.request.Request(url, headers={"User-Agent": "Peddy"})
    with to.open("wb") as file:
        try:
            with urllib.request.build_opener(_Redirects).open(request, timeout=STALLED_S) as answer:
                while data := answer.read(CHUNK):
                    if job.cancel.is_set():
                        raise Cancelled
                    got += len(data)
                    if got > wanted.size:
                        raise Failed(NOT_SURE, page=True)
                    sha.update(data)
                    _write(file, data)
                    job.part = got / wanted.size
        except urllib.error.HTTPError as e:
            raise Failed(NO_ANSWER, page=True) from e
        except (OSError, http.client.HTTPException) as e:
            log.info("download of %s: %s", job.app.name, e)
            raise Failed(NO_NETWORK) from e
    if got < wanted.size:           # the connection was closed early
        raise Failed(NO_NETWORK)
    if sha.hexdigest() != wanted.sha256:
        raise Failed(NOT_SURE, page=True)


def _write(file, data: bytes) -> None:
    try:
        file.write(data)
    except OSError as e:
        raise Failed(NO_ROOM) from e


def unpack(zipped: Path, app: App) -> Path:
    """The installer alone, by its exact name."""
    out = zipped.with_name(f"{app.setup}.exe")
    try:
        with zipfile.ZipFile(zipped) as z, z.open(out.name) as source, out.open("wb") as to:
            shutil.copyfileobj(source, to, CHUNK)
    except (KeyError, zipfile.BadZipFile) as e:
        raise Failed(NOT_SURE, page=True) from e
    except OSError as e:
        raise Failed(NO_ROOM) from e
    zipped.unlink()
    return out


def same(backup: Path, folder: Path) -> bool:
    """Whether all that was backed up is still there as it was. `copytree` keeps the times."""
    try:
        for old in backup.rglob("*"):
            if old.is_file():
                a, b = old.stat(), (folder / old.relative_to(backup)).stat()
                if a.st_size != b.st_size or abs(a.st_mtime - b.st_mtime) > 2:
                    return False
    except OSError:
        return False
    return True


def digest(path: Path) -> str:
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


class Installer:
    """`begin`, `cancel` and `tick` are for the window's thread, on which `call` runs a function."""

    def __init__(self, call, news: updates.Updates, say, open_page, path: Path | None = None) -> None:
        self.call, self.news, self.say, self.open_page = call, news, say, open_page
        self.path = path or store.HOME / "update"
        self.jobs: dict[str, Job] = {}
        self.queue: list[Job] = []
        self.lock = threading.Lock()
        self.thread: threading.Thread | None = None
        self.tidied = False

    # ---- what is shown

    def job(self, app: App) -> Job | None:
        return self.jobs.get(app.name)

    def state(self) -> tuple:
        """Another one means that an open bubble has to be painted again."""
        return tuple((n, j.phase, int(j.part * 100)) for n, j in self.jobs.items())

    @property
    def active(self) -> bool:
        return any(j.active for j in self.jobs.values())

    @property
    def replacing(self) -> str:
        """The app whose files are being changed right now, during which Peddy must not end by itself."""
        return next((n for n, j in self.jobs.items() if j.phase == "install"), "")

    # ---- the window's thread

    def begin(self, app: App) -> None:
        job = self.jobs.get(app.name)
        if job and job.active or self.replacing == PEDDY.name:
            return
        self.jobs[app.name] = job = Job(app)
        self._add(job)

    def cancel(self, app: App) -> None:
        """Until it is being installed. The other thread notices it soon."""
        job = self.jobs.get(app.name)
        if job and job.phase in ("wait", "load", "open"):
            job.cancel.set()
            self.jobs.pop(app.name)
            if job.phase == "open":         # no thread has it
                self._drop(app)

    def forget(self) -> tuple[str, ...]:
        """No more about those that failed. Returns the others."""
        self.jobs = {name: job for name, job in self.jobs.items() if job.active}
        return tuple(self.jobs)

    def tick(self) -> None:
        """Every few seconds: an app that had to be closed first may be closed now."""
        if not self.tidied:
            self.tidied = True
            threading.Thread(target=self._tidy, name="tidy", daemon=True).start()
        for job in list(self.jobs.values()):
            if job.phase == "open" and not win.running(job.app.mutex):
                job.phase = "wait"
                self._add(job)

    def _add(self, job: Job) -> None:
        with self.lock:
            self.queue.append(job)
            if not self.thread:
                self.thread = threading.Thread(target=self._work, name="installer", daemon=True)
                self.thread.start()

    # ---- the other thread

    def _work(self) -> None:
        while True:
            with self.lock:
                if not self.queue:
                    self.thread = None
                    return
                job = min(self.queue, key=lambda j: j.app is PEDDY)     # Peddy last: it ends with it
                self.queue.remove(job)
            if job.cancel.is_set():
                continue
            page = keep = False
            try:
                done = self._run(job)
            except Later:
                job.phase = "wait"
                with self.lock:
                    self.queue.append(job)
                continue
            except Cancelled:
                self._drop(job.app)
                continue
            except Failed as e:
                job.why, page, keep, done = e.why, e.page, e.keep, None
            except Exception:  # noqa: BLE001 - whatever it is, the old version is still there
                log.exception("update of %s", job.app.name)
                job.why, page, done = NOT_INSTALLED, True, None
            if done is None:
                log.info("update of %s: %s", job.app.name, job.why)
                job.phase = "failed"
                if not keep:
                    self._drop(job.app)
            self.call(lambda job=job, done=done, page=page: self._ended(job, done, page))

    def _run(self, job: Job) -> bool:
        """True: done. False: the app has to be closed first."""
        app, folder = job.app, self.path / job.app.repo
        if not job.setup:
            job.phase = "load"
            try:
                wanted = release(app)
            except urllib.error.HTTPError as e:
                raise Failed(NO_ANSWER, page=True) from e
            except (OSError, ValueError, http.client.HTTPException) as e:
                raise Failed(NO_NETWORK) from e
            job.version = wanted.version
            try:
                self._drop(app)
                folder.mkdir(parents=True, exist_ok=True)
                if shutil.disk_usage(folder).free < ROOM * wanted.size:
                    raise Failed(NO_ROOM)
                zipped = folder / f"{app.setup}.zip"
                download(f"{FILES}/{app.repo}/releases/download/{wanted.tag}/{zipped.name}", zipped, wanted, job)
                job.setup = unpack(zipped, app)
            except OSError as e:
                raise Failed(NO_ROOM) from e
            job.sha256 = digest(job.setup)
        elif digest(job.setup) != job.sha256:       # it has waited there for a while
            raise Failed(NOT_SURE, page=True)
        if job.cancel.is_set():
            raise Cancelled
        if app is PEDDY and self.queue:             # they were pressed while it was being downloaded
            raise Later
        job.phase = "install"
        log.info("installing %s %s", app.name, job.version)
        if app is PEDDY:
            self.news.updating(job.version)
            code = self._setup(job, "/Update")      # this is where the old Peddy ends, if all goes well
            self.news.updating("")
            log.info("the installer of Peddy returned %s", code)
            raise Failed(NOT_INSTALLED, page=True)
        job.was_on = job.was_on or win.running(app.mutex)
        self._remember(app, job.was_on, job.version)
        try:
            code = self._setup(job, "/S")
        except Failed as e:
            if not e.keep:
                self._settle(app)
            raise
        self._settle(app)
        log.info("the installer of %s returned %s", app.name, code)
        if code == OPEN and app.closing:
            vain, job.vain = job.vain, not win.running(app.mutex)
            if not (vain and job.vain):         # it may have been closed just now, but not twice in a row
                job.phase = "open"
                return False
        if code or updates.newer(job.version, self.news.find.version(app) or "0"):
            raise Failed(NOT_INSTALLED, page=True)
        self._drop(app)
        job.phase = "done"
        return True

    def _setup(self, job: Job, option: str) -> int:
        try:
            return win.launch([str(job.setup), option], Path.home()).wait(SETUP_S)
        except subprocess.TimeoutExpired as e:      # it is left alone, since ending it half way would do more harm
            raise Failed(NOT_INSTALLED, page=True, keep=True) from e
        except OSError as e:                        # e.g. Windows does not allow programs without a signature
            log.info("start of %s: %s", job.setup, e)
            raise Failed(NOT_INSTALLED, page=True) from e

    # ---- what an installer may leave behind

    def _remember(self, app: App, was_on: bool, to: str) -> None:
        """AI Battery's installer removes the old version before it copies the new one, and has it start with Windows also
        if you had switched that off."""
        folder, undo = self.news.find.folder(app), self.path / app.repo
        if not folder:              # removed in the meantime
            raise Failed(NOT_INSTALLED, page=True)
        if app.fragile:
            shutil.rmtree(undo / "backup", ignore_errors=True)
            try:
                shutil.copytree(folder, undo / "backup")
            except (OSError, shutil.Error) as e:
                raise Failed(NO_ROOM) from e
        store.write_json(undo / "undo.json", {"folder": str(folder), "on": was_on, "to": to,
                                              "start": win.starts_with_windows(app.run)})

    def _settle(self, app: App) -> None:
        """After its installer, or at the next start if Peddy did not get to it."""
        undo = self.path / app.repo
        was = store.read_json(undo / "undo.json")
        folder = Path(was["folder"]) if isinstance(was.get("folder"), str) and was["folder"] else None
        if not folder:
            return
        exe, backup = folder / app.exe, undo / "backup"
        # its installer writes the version down after the last file: without that, what is there may be only a part of it
        if (backup / app.exe).is_file() and updates.newer(was.get("to"), self.news.find.version(app) or "0") and \
                not same(backup, folder):
            log.info("putting the old %s back", app.name)
            shutil.rmtree(folder, ignore_errors=True)
            try:
                shutil.copytree(backup, folder, dirs_exist_ok=True)
            except (OSError, shutil.Error) as e:        # the backup stays for the next start
                raise Failed(NOT_INSTALLED, page=True, keep=True) from e
        if app.fragile and isinstance(was.get("start"), list):
            win.start_with_windows(app.run, was["start"])
        if was.get("on") is True and exe.is_file() and not win.running(app.mutex):
            win.launch([str(exe), *app.options], Path.home())
        (undo / "undo.json").unlink(missing_ok=True)

    def _drop(self, app: App) -> None:
        shutil.rmtree(self.path / app.repo, ignore_errors=True)

    def _tidy(self) -> None:
        """Some time after the start, when an installer that Peddy did not see the end of has come to one."""
        for app in updates.APPS:
            if app.setup and (self.path / app.repo).is_dir():
                time.sleep(TIDY_S)
                if self.job(app):
                    continue
                try:
                    self._settle(app)
                except Exception:  # noqa: BLE001 - the backup stays for another try
                    log.exception("settle %s", app.name)
                else:
                    self._drop(app)

    # ---- back on the window's thread

    def _ended(self, job: Job, done: bool | None, page: bool) -> None:
        name = job.app.name
        if done:
            if self.jobs.get(name) is job:
                self.jobs.pop(name)
            self.news.installed_now(name, job.version)
            self.say(updated(job.app, job.version))
        elif done is None:
            self.say(Line(f"{name}를 업데이트하지 못했어요", f"{job.why}. 쓰던 버전은 그대로예요", BAD))
            if page:
                self.open_page(job.app.page)
        else:
            self.say(Line(f"{name}를 닫으면 업데이트할게요", job.app.still_on, SAID))


def updated(app: App, version: str) -> Line:
    return Line(f"{app.name}를 업데이트했어요", f"이제 {ending(version, '이에요', '예요')}", SAID)
