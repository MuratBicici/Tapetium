"""Changing the Windows wallpaper."""

import ctypes
import logging
import sys
from pathlib import Path

from iumkit.desktop import current_wallpaper, same_file
from PySide6.QtGui import QImageReader

log = logging.getLogger("tapetium.desktop")
WINDOWS = sys.platform == "win32"
DIRECT = {".jpg", ".jpeg", ".png", ".bmp"}  # the rest is handed to Windows as a JPG copy


def set_wallpaper(path: str, work: Path) -> str:
    """Returns the file Windows now shows. Raises OSError when it did not work."""
    if not Path(path).is_file():
        raise OSError(f"not found: {path}")
    target = path
    if Path(path).suffix.lower() not in DIRECT:
        reader = QImageReader(path)
        reader.setAutoTransform(True)
        reader.setAllocationLimit(1024)
        # Two names in turn: Windows may ignore a file it already shows
        names = [work / "desktop-a.jpg", work / "desktop-b.jpg"]
        copy = names[1] if same_file(current_wallpaper(), str(names[0])) else names[0]
        if not reader.read().save(str(copy), "JPG", 96):
            raise OSError(f"could not convert: {path}")
        target = str(copy)
    if WINDOWS:
        user = ctypes.WinDLL("user32", use_last_error=True)
        if not user.SystemParametersInfoW(20, 0, target, 3):  # SPI_SETDESKWALLPAPER, save and announce
            raise OSError(f"Windows refused the picture, code {ctypes.get_last_error()}")
    return target
