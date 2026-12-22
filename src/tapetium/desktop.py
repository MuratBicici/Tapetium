"""Changing the Windows wallpaper."""

import ctypes
import hashlib
import logging
import sys
from contextlib import contextmanager
from ctypes import wintypes as w
from pathlib import Path

from iumkit.desktop import current_wallpaper, same_file
from PySide6.QtGui import QImageReader

log = logging.getLogger("tapetium.desktop")
WINDOWS = sys.platform == "win32"
DIRECT = {".jpg", ".jpeg", ".png", ".bmp"}  # the rest is handed to Windows as a JPG copy


class _Desktop:
    """Windows' IDesktopWallpaper: the only way to give a screen a wallpaper of its own."""

    SET, GET, PATH_AT, COUNT, RECT = 3, 4, 5, 6, 7  # places in its table

    def __init__(self, ole) -> None:
        self._ole, self._it = ole, ctypes.c_void_p()
        ole.CoCreateInstance(self._guid("{C2CF3110-460E-4fc1-B9D0-8A1C0C9CC4BD}"), None, 23, self._guid("{B92B56A9-8B55-4E14-9A89-0199BBB6F93B}"), ctypes.byref(self._it))
        self._table = ctypes.cast(ctypes.cast(self._it, ctypes.POINTER(ctypes.c_void_p))[0], ctypes.POINTER(ctypes.c_void_p))

    def _guid(self, text: str):
        guid = (ctypes.c_byte * 16)()
        self._ole.CLSIDFromString(ctypes.c_wchar_p(text), guid)
        return guid

    def _call(self, place: int, *arguments) -> int:
        """Raises OSError on failure. S_FALSE comes back as 1."""
        kinds = [type(a) for a in arguments]
        code = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, *kinds)(self._table[place])(self._it, *arguments)
        if code < 0:
            raise OSError(f"Windows' wallpaper service answered {code & 0xFFFFFFFF:#x}")
        return code

    def _text(self, place: int, argument) -> str:
        text = ctypes.c_void_p()
        self._call(place, argument, ctypes.pointer(text))
        try:
            return ctypes.wstring_at(text) if text else ""
        finally:
            self._ole.CoTaskMemFree(text)

    def screens(self) -> list[dict]:
        count, found = w.UINT(), []
        self._call(self.COUNT, ctypes.pointer(count))
        for i in range(count.value):
            place = w.RECT()
            try:
                screen = self._text(self.PATH_AT, w.UINT(i))
                if not screen or self._call(self.RECT, w.LPCWSTR(screen), ctypes.pointer(place)):
                    continue  # known to Windows, but not attached now
            except OSError:
                continue
            found.append({"id": screen, "left": place.left, "top": place.top, "width": place.right - place.left, "height": place.bottom - place.top})
        return found

    def shown(self, screen: str) -> str:
        return self._text(self.GET, w.LPCWSTR(screen))

    def put(self, screen: str, path: str) -> None:
        self._call(self.SET, w.LPCWSTR(screen), w.LPCWSTR(path))

    def close(self) -> None:
        ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)(self._table[2])(self._it)


@contextmanager
def _desktop():
    ole = ctypes.OleDLL("ole32")
    ole.CoTaskMemFree.argtypes, ole.CoTaskMemFree.restype = [ctypes.c_void_p], None
    try:
        ole.CoInitializeEx(None, 2)
        ours = True
    except OSError:  # this thread already uses COM in another way, which is fine
        ours = False
    try:
        desktop = _Desktop(ole)
        try:
            yield desktop
        finally:
            desktop.close()
    finally:
        if ours:
            ole.CoUninitialize()


def in_order(found: list[dict]) -> list[dict]:
    """Screens as they stand on the desk, from left to right. The one at 0, 0 is Windows' main one."""
    return [{**s, "main": s["left"] == 0 and s["top"] == 0} for s in sorted(found, key=lambda s: (s["left"], s["top"]))]


def screens() -> list[dict]:
    """The attached screens with the file each one shows. Asks another process, so not on the interface's thread."""
    if not WINDOWS:
        return []
    try:
        with _desktop() as desktop:
            return [{**s, "shown": desktop.shown(s["id"])} for s in in_order(desktop.screens())]
    except OSError as error:
        log.warning("The screens could not be asked: %s", error)
        return []


def set_wallpaper(path: str, work: Path, screen: str = "") -> str:
    """On one screen, or on all of them. Returns the file Windows now shows there. Raises OSError when it did not work."""
    if not Path(path).is_file():
        raise OSError(f"not found: {path}")
    target = path
    if Path(path).suffix.lower() not in DIRECT:
        reader = QImageReader(path)
        reader.setAutoTransform(True)
        reader.setAllocationLimit(1024)
        # Two names in turn: Windows may ignore a file it already shows. A screen with a picture of its own has its own two
        mark = f"-{hashlib.sha256(screen.encode()).hexdigest()[:8]}" if screen else ""
        names = [work / f"desktop{mark}-a.jpg", work / f"desktop{mark}-b.jpg"]
        now = next((s["shown"] for s in screens() if s["id"] == screen), "") if screen else current_wallpaper()
        copy = names[1] if same_file(now, str(names[0])) else names[0]
        if not reader.read().save(str(copy), "JPG", 96):
            raise OSError(f"could not convert: {path}")
        target = str(copy)
    if WINDOWS and screen:
        with _desktop() as desktop:
            desktop.put(screen, target)
    elif WINDOWS:
        user = ctypes.WinDLL("user32", use_last_error=True)
        if not user.SystemParametersInfoW(20, 0, target, 3):  # SPI_SETDESKWALLPAPER, save and announce
            raise OSError(f"Windows refused the picture, code {ctypes.get_last_error()}")
    return target
