"""Puts the engine and the gallery together."""

from pathlib import Path
from typing import ClassVar

from iumkit.manifest import Manifest
from iumkit.module import Module, run

from . import schedule
from .gallery import Gallery

HERE = Path(__file__).resolve().parent


class Tapetium(Module):
    defaults: ClassVar[dict] = {"folders": [], "shortcut": "ctrl+alt+w", "schedule": False, "starts": schedule.DEFAULT_STARTS, "live_file": "", "live_format": "css",
                                "screen": ""}
    menu = (("tray_open", "show"), ("tray_next", "next"), ("tray_random", "random"), ("settings", "settings"))

    def __init__(self, qt, manifest=None, folder=HERE, host=None) -> None:
        super().__init__(qt, manifest or Manifest.load(HERE / "module.json"), folder, host=host)
        self.gallery = Gallery(self.settings, self.theme)
        self.gallery.closeRequested.connect(self._close)
        self.gallery.dialogChanged.connect(self.dialog)
        self.gallery.look_at_screens()
        self.gallery.follow_desktop()
        self.gallery.scan()
        self.gallery.tick()

    def context(self):
        return {"gallery": self.gallery}

    def handle(self, command: str) -> None:
        if command in ("next", "random"):
            self.gallery.step(shuffle=command == "random")
        else:
            super().handle(command)

    def opened(self) -> None:
        self.gallery.open()

    def _close(self) -> None:
        self.closed()
        self.gallery.closed()

    def stop(self) -> None:
        self.gallery.copy_pool.clear()
        self.gallery.copy_pool.waitForDone(2000)
        self.gallery.slow_pool.waitForDone(5000)
        super().stop()


def main() -> int:
    return run(Tapetium, HERE)
