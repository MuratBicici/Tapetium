"""Finds the pictures and keeps ready-made copies of them, so the gallery never waits for a 4K file."""

import hashlib
import logging
import math
import os
import re
import stat
from pathlib import Path

from PySide6.QtCore import QObject, QRectF, QRunnable, QSize, Qt, QUrl, Signal
from PySide6.QtGui import QImage, QImageReader, QPainter, QPainterPath

log = logging.getLogger("tapetium.library")
TYPES = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}
CARD = (640, 360)
RADIUS = 34
CLOUD_ONLY = 0x400000 | 0x1000  # recall on data access, offline


def pretty_name(stem: str) -> tuple[str, str]:
    """'202300346-ProjectSEKAI-YoisakiKanade' -> ('Yoisaki Kanade', 'Project SEKAI')"""
    def split(text: str) -> str:
        text = re.sub(r"(?<=[a-zçğıöşü])(?=[A-ZÇĞİÖŞÜ])", " ", text.replace("_", " "))
        return re.sub(r"\s+", " ", text).strip()

    parts = [p for p in re.sub(r"^\d{6,}-", "", stem).split("-") if p.strip(" _")]
    if len(parts) >= 2:
        return split(parts[-1]), split(" ".join(parts[:-1]))
    return split(stem) or stem, ""


def scan(folders: list[str]) -> list[dict]:
    found: list[dict] = []
    seen: set[str] = set()
    for folder in folders:
        root = Path(folder)
        for where, below, names in os.walk(root, onerror=lambda e: log.warning("Skipped: %s", e)):
            below[:] = sorted((b for b in below if not b.startswith(".")), key=str.casefold)
            for name in sorted(names, key=str.casefold):
                file = Path(where) / name
                key = os.path.normcase(str(file))
                if file.suffix.lower() not in TYPES or name.startswith(".") or key in seen:
                    continue
                try:
                    info = file.stat()
                except OSError:
                    continue
                if not stat.S_ISREG(info.st_mode) or info.st_size == 0:
                    continue
                seen.add(key)
                inner = file.relative_to(root)
                title, group = pretty_name(file.stem)
                # With several folders the folder itself is a tab, with one folder its subfolders are
                tab = inner.parts[0] if len(inner.parts) > 1 else (root.name if len(folders) > 1 else "")
                found.append({"path": str(file), "tab": tab, "title": title, "group": group, "time": str(info.st_mtime_ns),
                              "cloud": bool(getattr(info, "st_file_attributes", 0) & CLOUD_ONLY)})
    return found


class ScanJob(QRunnable):
    class Signals(QObject):
        done = Signal(object)

    def __init__(self, folders: list[str]) -> None:
        super().__init__()
        self.setAutoDelete(False)
        self.folders, self.signals = folders, ScanJob.Signals()

    def run(self) -> None:
        try:
            result = scan(self.folders)
        except Exception:
            log.exception("The folders could not be read")
            result = []
        self.signals.done.emit(result)


def copy_names(folder: Path, item: dict, screen: tuple[int, int]) -> tuple[Path, Path]:
    key = hashlib.blake2b(f"1|{item['path']}|{item['time']}|{CARD}|{RADIUS}|{screen}".encode(), digest_size=12).hexdigest()
    return folder / f"{key}.png", folder / f"{key}.jpg"


class CopyJob(QRunnable):
    """Makes two copies of a picture: the rounded card and the scene that covers the screen."""

    class Signals(QObject):
        done = Signal(str, str, str)

    def __init__(self, path: str, card: Path, scene: Path, screen: tuple[int, int]) -> None:
        super().__init__()
        self.setAutoDelete(False)
        self.path, self.card, self.scene, self.screen = path, card, scene, screen
        self.signals = CopyJob.Signals()

    def run(self) -> None:
        try:
            if self.card.exists() and self.scene.exists():
                for file in (self.card, self.scene):
                    os.utime(file)  # recently used copies are the last to be cleaned up
            else:
                self._make()
            card, scene = (QUrl.fromLocalFile(str(f)).toString() for f in (self.card, self.scene))
        except Exception as error:  # noqa: BLE001  (whatever goes wrong, the interface needs an answer)
            log.warning("No copy of %s: %s", self.path, error)
            card = scene = ""
        self.signals.done.emit(self.path, card, scene)

    def _make(self) -> None:
        self.card.parent.mkdir(parents=True, exist_ok=True)
        reader = QImageReader(self.path)
        reader.setDecideFormatFromContent(True)
        reader.setAutoTransform(True)
        reader.setAllocationLimit(1024)
        size = reader.size()
        sideways = bool(reader.transformation().value & 4)
        width, height = self.screen[::-1] if sideways else self.screen
        if size.isValid() and not size.isEmpty():
            ratio = max(width / size.width(), height / size.height())
            if ratio < 1:  # enough to cover the screen, small pictures are never enlarged
                reader.setScaledSize(QSize(math.ceil(size.width() * ratio), math.ceil(size.height() * ratio)))
        image = reader.read()
        if image.isNull():
            raise ValueError(reader.errorString())
        if image.hasAlphaChannel():
            flat = QImage(image.size(), QImage.Format.Format_RGB32)
            flat.fill(Qt.GlobalColor.black)
            painter = QPainter(flat)
            painter.drawImage(0, 0, image)
            painter.end()
            image = flat
        self._save(image, self.scene, "JPG", 94)

        w, h = CARD
        ratio = max(w / image.width(), h / image.height())
        small = image.scaled(math.ceil(image.width() * ratio), math.ceil(image.height() * ratio),
                             Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
        card = QImage(w, h, QImage.Format.Format_ARGB32_Premultiplied)
        card.fill(Qt.GlobalColor.transparent)
        painter = QPainter(card)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        mask = QPainterPath()
        mask.addRoundedRect(QRectF(0, 0, w, h), RADIUS, RADIUS)
        painter.setClipPath(mask)
        painter.drawImage((w - small.width()) // 2, (h - small.height()) // 3, small)
        painter.end()
        self._save(card, self.card, "PNG", -1)

    @staticmethod
    def _save(image: QImage, target: Path, kind: str, quality: int) -> None:
        temp = target.with_name(target.name + ".tmp")
        if not image.save(str(temp), kind, quality):
            raise OSError(f"could not write {target}")
        os.replace(temp, target)


def prune(folder: Path, limit: int) -> None:
    """Removes the copies that were not used for the longest time."""
    files = []
    for file in folder.glob("*.*"):
        try:
            info = file.stat()
            files.append((info.st_mtime, info.st_size, file))
        except OSError:
            continue
    total = sum(size for _, size, _ in files)
    for _, size, file in sorted(files, key=lambda f: f[0]):
        if total <= limit:
            return
        try:
            file.unlink()
            total -= size
        except OSError:
            continue  # shown right now
