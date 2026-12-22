"""What the interface talks to."""

import logging
import math
import os
import random
from datetime import datetime
from pathlib import Path

from iumkit import palette
from iumkit.paths import module_root
from iumkit.store import Settings, read_json, write_json
from iumkit.theme import Theme
from PySide6.QtCore import Property, QObject, QRunnable, QStandardPaths, QThreadPool, QTimer, QUrl, Signal, Slot
from PySide6.QtGui import QGuiApplication

from . import desktop, export, schedule
from .library import CopyJob, ScanJob, copy_names, pretty_name, prune

log = logging.getLogger("tapetium.gallery")
CACHE_LIMIT = 600 * 1024 * 1024


class ApplyJob(QRunnable):
    """Changes the wallpaper (or only reads its colours) away from the interface."""

    class Signals(QObject):
        done = Signal(str, str, object)  # picture, file Windows shows ("" on failure), colours or None

    def __init__(self, path: str, work: Path, change: bool, screen: str = "") -> None:
        super().__init__()
        self.setAutoDelete(False)
        self.path, self.work, self.change, self.screen, self.signals = path, work, change, screen, ApplyJob.Signals()
        self.now = ""  # what Windows calls the wallpaper afterwards; with a picture for each screen that need not be this one

    def run(self) -> None:
        shown, colors = "", None
        try:
            if self.screen:
                shown = desktop.set_wallpaper(self.path, self.work, self.screen)
                main = next((s["shown"] for s in desktop.screens() if s["main"]), "")
                self.now = desktop.current_wallpaper()
                colors = palette.from_file(main or shown)  # the family takes its colours from the main screen
            else:
                shown = self.now = desktop.set_wallpaper(self.path, self.work) if self.change else self.path
                colors = palette.from_file(shown)
        except Exception as error:  # noqa: BLE001  (whatever goes wrong, the interface needs an answer)
            log.error("The wallpaper did not change: %s", error)
        self.signals.done.emit(self.path, shown, colors)


class Gallery(QObject):
    itemsChanged = Signal()
    foldersChanged = Signal()
    partsChanged = Signal()
    activePartChanged = Signal()
    copyReady = Signal(str, str, str)
    favoriteChanged = Signal(str, bool)
    applied = Signal(str, bool)
    opened = Signal(str)
    closeRequested = Signal()
    dialogChanged = Signal(bool)
    previewChanged = Signal(str, "QVariantMap")
    screensChanged = Signal()

    def __init__(self, settings: Settings, theme: Theme, now=datetime.now) -> None:
        super().__init__()
        self.settings, self.theme, self._now = settings, theme, now
        self.root = module_root("tapetium")
        self.cache = self.root / "cache"
        self._library_file, self._state_file = self.root / "library.json", self.root / "state.json"
        saved = read_json(self._library_file, {})
        self._favorites = {p for p in saved.get("favorites", []) if isinstance(p, str)}
        stored = saved.get("parts", {}) if isinstance(saved.get("parts"), dict) else {}
        self._parts = {part: [p for p in stored.get(part, []) if isinstance(p, str)] for part in schedule.PARTS}
        self._state = read_json(self._state_file, {})
        self._items: list[dict] = []
        self._copies: dict[str, tuple[str, str]] = {}
        self._running: dict[str, CopyJob] = {}
        self._jobs: set = set()
        self._screen = (0, 0)
        self._scanning = self._rescan = False
        self._was_active = ""
        self._attached: list[dict] = []  # with more than one screen: what desktop.screens() said last
        self.copy_pool = QThreadPool(self)
        self.copy_pool.setMaxThreadCount(max(2, min(4, (os.cpu_count() or 4) // 2)))
        self.slow_pool = QThreadPool(self)  # one at a time, so wallpapers change in the order they were chosen
        self.slow_pool.setMaxThreadCount(1)
        settings.changed.connect(self._setting_changed)
        self.clock = QTimer(self, interval=20_000)
        self.clock.timeout.connect(self.tick)
        self.clock.start()

    # --- pictures ---
    items = Property("QVariantList", lambda self: self._items, notify=itemsChanged)

    def _folders(self) -> list[str]:
        return [f for f in self.settings.get("folders") if isinstance(f, str)]

    folders = Property("QVariantList", lambda self: [{"path": f, "missing": not Path(f).is_dir()} for f in self._folders()], notify=foldersChanged)

    @Property(str, constant=True)
    def suggestion(self) -> str:
        """A folder to offer on the first start."""
        pictures = Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.PicturesLocation))
        for name in ("Wallpapers", "Wallpaper", "Duvar Kağıtları"):
            if (pictures / name).is_dir():
                return str(pictures / name)
        return ""

    @Slot()
    def scan(self) -> None:
        if self._scanning:
            self._rescan = True
            return
        self._scanning = True
        job = ScanJob(self._folders())
        self._jobs.add(job)
        job.signals.done.connect(lambda found, job=job: self._scanned(found, job))
        self.slow_pool.start(job)

    def _scanned(self, found: list[dict], job: ScanJob) -> None:
        self._jobs.discard(job)
        self._scanning = False
        if self._rescan:
            self._rescan = False
            self.scan()
            return
        before = {item["path"]: item["time"] for item in self._items}
        if found != self._items:
            for item in found:
                if before.get(item["path"]) != item["time"]:
                    self._copies.pop(item["path"], None)
            self._items = found
            self.itemsChanged.emit()
        self.foldersChanged.emit()

    def _screen_size(self) -> tuple[int, int]:
        sizes = [(math.ceil(s.geometry().width() * s.devicePixelRatio()), math.ceil(s.geometry().height() * s.devicePixelRatio())) for s in QGuiApplication.screens()]
        return (max(s[0] for s in sizes), max(s[1] for s in sizes)) if sizes else (1920, 1080)

    @Slot("QVariantMap", int)
    def prepare(self, item: dict, priority: int) -> None:
        """Asks for the copies of one picture. The answer comes with copyReady."""
        path = item.get("path", "")
        if not path or path in self._copies or path in self._running:
            return
        job = CopyJob(path, *copy_names(self.cache, item, self._screen), self._screen)
        self._running[path] = job
        job.signals.done.connect(self._copied)
        self.copy_pool.start(job, priority)

    def _copied(self, path: str, card: str, scene: str) -> None:
        job = self._running.pop(path, None)
        if job:
            # The signal object is still in use while its signal is delivered, let go of it a moment later
            QTimer.singleShot(0, lambda job=job: None)
        self._copies[path] = (card, scene)
        self.copyReady.emit(path, card, scene)

    @Slot(str, result=str)
    def card(self, path: str) -> str:
        return self._copies.get(path, ("", ""))[0]

    @Slot(str, result=str)
    def scene(self, path: str) -> str:
        return self._copies.get(path, ("", ""))[1]

    @Slot(str, result=bool)
    def broken(self, path: str) -> bool:
        return self._copies.get(path) == ("", "")

    # --- screens ---
    @staticmethod
    def _several() -> bool:
        return len(QGuiApplication.screens()) > 1

    def look_at_screens(self) -> None:
        """Only with more than one: a single screen needs no choice."""
        if not self._several():
            self._know([])
            return
        found: list[dict] = []
        job = _Task(lambda: found.extend(desktop.screens()))
        self._jobs.add(job)

        def done(job=job) -> None:
            QTimer.singleShot(0, lambda: self._jobs.discard(job))
            self._know(found if len(found) > 1 else [])

        job.signals.done.connect(done)
        self.slow_pool.start(job)

    def _know(self, found: list[dict]) -> None:
        if found != self._attached:
            self._attached = found
            self.screensChanged.emit()

    screens = Property("QVariantList", lambda self: [{"id": s["id"], "size": f"{s['width']} × {s['height']}"} for s in self._attached], notify=screensChanged)

    @Property(str, notify=screensChanged)
    def screen(self) -> str:
        """The screen that gets the picture; "" for all of them. One that is not attached now is left alone."""
        wanted = self.settings.get("screen")
        return wanted if any(s["id"] == wanted for s in self._attached) else ""

    @Slot(str)
    def chooseScreen(self, screen: str) -> None:
        self.settings.set("screen", screen)
        self.screensChanged.emit()

    @Slot()
    def nextScreen(self) -> None:
        ids = ["", *(s["id"] for s in self._attached)]
        if len(ids) > 1:
            self.chooseScreen(ids[(ids.index(self.screen) + 1) % len(ids)])

    # --- opening and closing ---
    def open(self) -> None:
        self.look_at_screens()
        screen = self._screen_size()
        if screen != self._screen:
            self._screen = screen
            self._copies.clear()
        self.follow_desktop()
        self.opened.emit(self.current())
        self.scan()

    @Slot()
    def close(self) -> None:
        self.closeRequested.emit()

    def closed(self) -> None:
        # Copies may have been cleaned up since; asking again is cheap
        self._copies.clear()
        job = _Task(lambda: prune(self.cache, CACHE_LIMIT))
        self._jobs.add(job)
        job.signals.done.connect(lambda job=job: self._jobs.discard(job))
        self.slow_pool.start(job)

    @Slot(bool)
    def dialog(self, is_open: bool) -> None:
        self.dialogChanged.emit(is_open)

    # --- favourites and parts of the day ---
    def _save_library(self) -> None:
        try:
            write_json(self._library_file, {"favorites": sorted(self._favorites), "parts": self._parts})
        except OSError as error:
            log.error("The library could not be saved: %s", error)

    @Slot(str, result=bool)
    def isFavorite(self, path: str) -> bool:
        return path in self._favorites

    @Slot(str)
    def toggleFavorite(self, path: str) -> None:
        self._favorites ^= {path}
        self._save_library()
        self.favoriteChanged.emit(path, path in self._favorites)

    parts = Property("QVariantMap", lambda self: self._parts, notify=partsChanged)

    @Property(str, notify=activePartChanged)
    def activePart(self) -> str:
        return schedule.current(self._now(), self._starts())[0] if self.settings.get("schedule") else ""

    def _starts(self) -> list[str]:
        starts = self.settings.get("starts")
        return starts if schedule.valid_starts(starts) else schedule.DEFAULT_STARTS

    @Slot(str, str)
    def togglePart(self, part: str, path: str) -> None:
        if part not in self._parts or not path:
            return
        paths = self._parts[part]
        if path in paths:
            paths.remove(path)
        else:
            paths.append(path)
            if not self.settings.get("schedule"):
                # Choosing a part of the day is how the feature is switched on. The wallpaper stays until the next part
                self._remember(part=schedule.current(self._now(), self._starts())[1])
                self.settings.set("schedule", True)
        self._save_library()
        self.partsChanged.emit()

    @Slot(int, str, result=bool)
    def setStart(self, index: int, text: str) -> bool:
        starts = list(self._starts())
        value = schedule.minutes(text)
        if not 0 <= index < len(starts) or value is None:
            return False
        starts[index] = f"{value // 60:02d}:{value % 60:02d}"
        if not schedule.valid_starts(starts):
            return False
        self._remember(part=schedule.current(self._now(), starts)[1])  # a changed time is not a reason to change the wallpaper now
        self.settings.set("starts", starts)
        return True

    def tick(self) -> None:
        active = self.activePart
        if active != self._was_active:
            self._was_active = active
            self.activePartChanged.emit()
        if not active:
            return
        part, key = schedule.current(self._now(), self._starts())
        if self._state.get("part") == key:
            return
        self._remember(part=key)
        path = schedule.pick([p for p in self._parts[part] if Path(p).is_file()], key)
        if path and path != self.current():
            log.info("It is %s now: %s", part, path)
            self._start(path)

    # --- wallpaper ---
    def _remember(self, **values) -> None:
        self._state.update(values)
        try:
            write_json(self._state_file, self._state)
        except OSError as error:
            log.error("The state could not be saved: %s", error)

    @Slot(result=str)
    def current(self) -> str:
        """The picture on the desktop (on the chosen screen), as a path from the library when we know it."""
        if self.screen:
            shown = next(s["shown"] for s in self._attached if s["id"] == self.screen)
            ours = self._state.get("screens", {}).get(self.screen, {})
            if shown and desktop.same_file(shown, ours.get("shown", "")):
                return ours["picture"]
            if found := next((i["path"] for i in self._items if desktop.same_file(i["path"], shown)), ""):
                return found
        shown = desktop.current_wallpaper()
        if not shown or desktop.same_file(shown, self._state.get("shown", "")):
            return self._state.get("picture", "")
        return next((i["path"] for i in self._items if desktop.same_file(i["path"], shown)), shown)

    def follow_desktop(self) -> None:
        """The wallpaper was changed somewhere else: take over its colours."""
        shown = desktop.current_wallpaper()
        if shown and not desktop.same_file(shown, self._state.get("shown", "")) and Path(shown).is_file():
            self._start(shown, change=False)

    @Slot(str)
    def apply(self, path: str) -> None:
        if self.settings.get("schedule"):
            self._remember(part=schedule.current(self._now(), self._starts())[1])  # a choice by hand stays until the next part
        self._start(path, screen=self.screen)

    def _start(self, path: str, change: bool = True, screen: str = "") -> None:
        job = ApplyJob(path, self.root, change, screen)
        self._jobs.add(job)
        job.signals.done.connect(lambda picture, shown, colors, job=job: self._finished(picture, shown, colors, job))
        self.slow_pool.start(job)

    def _finished(self, picture: str, shown: str, colors: dict | None, job: ApplyJob) -> None:
        QTimer.singleShot(0, lambda: self._jobs.discard(job))
        if shown and job.screen:
            own = {**self._state.get("screens", {}), job.screen: {"picture": picture, "shown": shown}}
            main = any(s["id"] == job.screen and s["main"] for s in self._attached)
            self._remember(shown=job.now, screens=own, **({"picture": picture} if main else {}))
            self._know([{**s, "shown": shown} if s["id"] == job.screen else s for s in self._attached])
        elif shown:
            self._remember(picture=picture, shown=shown, screens={})
            self._know([{**s, "shown": shown} for s in self._attached] if job.change else self._attached)
        if colors:
            self.theme.publish(colors, job.now)
            self._write_live()
        if job.change:
            self.applied.emit(picture, bool(shown))

    def step(self, shuffle: bool) -> None:
        """Next or random wallpaper without opening the gallery. Favourites first, if there are any."""
        if not self._items:
            return
        paths = [i["path"] for i in self._items]
        paths = [p for p in paths if p in self._favorites] or paths
        now = self.current()
        if shuffle:
            others = [p for p in paths if p != now]
            if others:
                self.apply(random.choice(others))
        else:
            self.apply(paths[(paths.index(now) + 1) % len(paths) if now in paths else 0])

    # --- folders ---
    @Slot(str, result=str)
    def localPath(self, url: str) -> str:
        return os.path.normpath(QUrl(url).toLocalFile()) if url.startswith("file:") else os.path.normpath(url)

    @Slot(str)
    def addFolder(self, url: str) -> None:
        folder = self.localPath(url)
        if Path(folder).is_dir() and not any(desktop.same_file(folder, f) for f in self._folders()):
            self.settings.set("folders", [*self._folders(), folder])

    @Slot(str)
    def removeFolder(self, folder: str) -> None:
        self.settings.set("folders", [f for f in self._folders() if f != folder])

    def _setting_changed(self, key: str) -> None:
        if key == "folders":
            self.foldersChanged.emit()
            self.scan()
        elif key in ("schedule", "starts"):
            self.tick()
            self.activePartChanged.emit()
        elif key in ("live_file", "live_format"):
            self._write_live()

    # --- palette ---
    def _palette_name(self) -> str:
        return pretty_name(Path(self.current()).stem)[0] if self.current() else "Tapetium"

    formats = Property("QVariantList", lambda self: [{"id": k, "name": n, "suffix": s} for k, (n, s) in export.FORMATS.items()], constant=True)

    @Slot(str)
    def preview(self, path: str) -> None:
        """Colours of a picture that is not the wallpaper yet."""
        scene = QUrl(self.scene(path)).toLocalFile()
        colors = palette.from_file(scene or path)
        if colors:
            self.previewChanged.emit(path, colors)

    @Slot(str)
    def copyText(self, text: str) -> None:
        QGuiApplication.clipboard().setText(text)

    @Slot("QVariantMap", str, str)
    def copyPalette(self, colors: dict, kind: str, name: str) -> None:
        self.copyText(export.render(colors, kind, name))

    @Slot("QVariantMap", str, str, str, result=bool)
    def savePalette(self, colors: dict, kind: str, name: str, url: str) -> bool:
        return self._write(Path(self.localPath(url)), export.render(colors, kind, name))

    def _write_live(self) -> None:
        file, kind = self.settings.get("live_file"), self.settings.get("live_format")
        if file and kind in export.FORMATS:
            self._write(Path(file), export.render(self.theme.colors, kind, self._palette_name()))

    @staticmethod
    def _write(file: Path, text: str) -> bool:
        try:
            temp = file.with_name(file.name + ".tmp")
            temp.write_text(text, encoding="utf-8", newline="\n")
            os.replace(temp, file)
            return True
        except OSError as error:
            log.error("%s could not be written: %s", file, error)
            return False


class _Task(QRunnable):
    class Signals(QObject):
        done = Signal()

    def __init__(self, work) -> None:
        super().__init__()
        self.setAutoDelete(False)
        self.work, self.signals = work, _Task.Signals()

    def run(self) -> None:
        try:
            self.work()
        except Exception:
            log.exception("Background work failed")
        self.signals.done.emit()
