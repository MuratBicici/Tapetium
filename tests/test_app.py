"""The real interface with made-up pictures. Needs a screen; in CI on Linux it runs under xvfb."""

import os
from datetime import datetime, timedelta
from pathlib import Path

import pytest
from PySide6.QtCore import QEventLoop, QPoint, Qt, QTimer
from PySide6.QtGui import QColor, QImage
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from tapetium import desktop
from tapetium.main import Tapetium


def wait(ms):
    loop = QEventLoop()
    QTimer.singleShot(ms, loop.quit)
    loop.exec()


def until(check, ms=10000):
    for _ in range(ms // 20):
        if check():
            return True
        wait(20)
    return False


class App:
    def __init__(self, qt, pictures, shown):
        self.module, self.pictures, self.shown = Tapetium(qt), pictures, shown
        self.gallery, self.settings = self.module.gallery, self.module.settings

    def open(self):
        self.module.handle("show")
        assert until(lambda: self["chrome"] == 1 and self["arrival"] == 1)

    def closed(self):
        return until(lambda: not self.module.window.isVisible())

    def __getitem__(self, name):
        value = self.module.window.root().property(name)
        return value.toVariant() if hasattr(value, "toVariant") else value

    def key(self, key, modifier=Qt.KeyboardModifier.NoModifier):
        QTest.keyClick(self.module.window.view, key, modifier)
        wait(30)

    def find(self, name):
        def walk(item):
            for child in item.childItems():
                yield child
                yield from walk(child)
        return next(i for i in walk(self.module.window.view.contentItem()) if i.objectName() == name)

    def click(self, name):
        item = self.find(name)
        center = item.mapToScene(item.boundingRect().center()).toPoint()
        QTest.mouseClick(self.module.window.view, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(center))
        wait(400)


@pytest.fixture(scope="session")
def qt():
    app = QApplication.instance() or QApplication([])
    app.setQuitOnLastWindowClosed(False)
    return app


@pytest.fixture
def app(qt, tmp_path, monkeypatch):
    monkeypatch.setenv("IUM_HOME", str(tmp_path / "home"))
    folder = tmp_path / "Pictures"
    (folder / "Sea").mkdir(parents=True)
    for i in range(12):
        image = QImage(800, 500, QImage.Format.Format_RGB32)
        image.fill(QColor.fromHsv(i * 30, 200, 200))
        image.save(str(folder / ("Sea" if i % 3 == 0 else "") / f"pic{i:02d}.png"))
    (folder / "zz-broken.jpg").write_bytes(b"not a picture")
    shown = []

    def set_wallpaper(path, _work, _screen=""):
        if "refuse" in os.environ.get("TAPETIUM_TEST", ""):
            raise OSError("refused")
        assert Path(path).is_file()
        shown.append(path)
        return path

    monkeypatch.setattr(desktop, "set_wallpaper", set_wallpaper)
    monkeypatch.setattr(desktop, "current_wallpaper", lambda: shown[-1] if shown else "")
    app = App(qt, folder, shown)
    yield app
    app.module.stop()
    wait(100)


def test_first_start_to_wallpaper(app, caplog):
    app.open()
    assert app["firstRun"] and app["item"] is None
    app.gallery.addFolder(str(app.pictures))
    assert until(lambda: len(app["shownItems"]) == 13)
    assert [t["name"] for t in app["tabs"]][2:] == ["Sea"]
    for _ in range(3):
        app.key(Qt.Key.Key_Right)
    picked = app["item"]["path"]
    before = dict(app.module.theme.colors)
    assert until(lambda: app.gallery.scene(picked))
    app.key(Qt.Key.Key_Return)
    assert app.closed()
    assert app.shown == [picked] and app.module.theme.colors != before
    app.open()
    assert app["item"]["path"] == picked  # opens on the current wallpaper
    app.key(Qt.Key.Key_Escape)
    assert app.closed()
    assert not [r for r in caplog.records if "QML" in r.getMessage()]


def ready(app):
    app.settings.set("folders", [str(app.pictures)])
    assert until(lambda: len(app.gallery.items) == 13)
    app.open()


def test_favourites_and_tabs(app):
    ready(app)
    app.key(Qt.Key.Key_Right)
    favorite = app["item"]["path"]
    app.key(Qt.Key.Key_F)
    app.key(Qt.Key.Key_Tab)
    assert [i["path"] for i in app["shownItems"]] == [favorite]
    app.key(Qt.Key.Key_F)
    assert app["shownItems"] == [] and app["item"] is None
    app.key(Qt.Key.Key_Tab)
    assert app["tab"] == "/Sea" and len(app["shownItems"]) == 4
    app.key(Qt.Key.Key_End)
    assert app["selected"] == 3


def test_broken_picture_is_not_applied(app):
    ready(app)
    broken = str(app.pictures / "zz-broken.jpg")
    while app["item"]["path"] != broken:
        app.key(Qt.Key.Key_Right)
    assert until(lambda: app.gallery.broken(broken))
    app.key(Qt.Key.Key_Return)
    assert not app["applying"] and app.shown == []


def test_refused_wallpaper_returns_to_the_gallery(app, monkeypatch):
    ready(app)
    monkeypatch.setenv("TAPETIUM_TEST", "refuse")
    app.key(Qt.Key.Key_Return)
    assert until(lambda: app["notice"] != "")
    assert until(lambda: app["chrome"] == 1) and app.module.window.isVisible() and not app["applying"]


def test_schedule(app):
    now = [datetime(2026, 12, 17, 15, 0)]
    app.gallery._now = lambda: now[0]
    ready(app)
    night = app["item"]["path"]
    app.key(Qt.Key.Key_4)
    assert app.settings.get("schedule") and app.gallery.parts["night"] == [night]
    app.key(Qt.Key.Key_Right)
    by_hand = app["item"]["path"]
    app.key(Qt.Key.Key_Return)
    assert app.closed() and app.shown == [by_hand]
    now[0] = datetime(2026, 12, 17, 17, 59)
    app.gallery.tick()
    now[0] = datetime(2026, 12, 17, 18, 1)  # nothing was chosen for the evening
    app.gallery.tick()
    wait(300)
    assert app.shown == [by_hand]
    now[0] = datetime(2026, 12, 17, 22, 0)
    app.gallery.tick()
    assert until(lambda: app.shown == [by_hand, night])
    app.gallery.apply(by_hand)  # a choice by hand stays for the rest of the night
    assert until(lambda: len(app.shown) == 3)
    for minute in range(0, 400, 50):
        now[0] = datetime(2026, 12, 17, 22, 0) + timedelta(minutes=minute)
        app.gallery.tick()
    wait(300)
    assert app.shown[-1] == by_hand
    now[0] = datetime(2026, 12, 18, 22, 5)
    app.gallery.tick()
    assert until(lambda: app.shown[-1] == night)


def test_settings_panel(app):
    ready(app)
    app.click("settingsButton")
    assert app["panel"] == "settings"
    app.click("switch schedule")
    assert app.settings.get("schedule") is True
    app.click("time1")
    for digit in (Qt.Key.Key_1, Qt.Key.Key_2, Qt.Key.Key_3, Qt.Key.Key_0):
        app.key(digit)
    app.key(Qt.Key.Key_Return)
    assert app.settings.get("starts")[1] == "12:30"
    app.click("shortcut")
    app.key(Qt.Key.Key_K, Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.ShiftModifier)
    assert app.settings.get("shortcut") == "ctrl+shift+k"
    app.settings.set("language", "tr")
    wait(100)
    assert app["tabs"][0]["name"] == "Tümü"
    app.key(Qt.Key.Key_Escape)
    assert app["panel"] == "" and app.module.window.isVisible()


def test_colours_and_the_file_that_follows(app, tmp_path):
    ready(app)
    app.key(Qt.Key.Key_C)
    wait(700)
    file = tmp_path / "colors.css"
    app.settings.set("live_file", str(file))
    assert "--accent" in file.read_text()
    first = file.read_text()
    app.key(Qt.Key.Key_Escape)
    app.key(Qt.Key.Key_PageDown)
    app.key(Qt.Key.Key_Return)
    assert app.closed()
    assert file.read_text() != first and app.module.theme.colors["accent"] in file.read_text()


def test_interface_is_unloaded_and_comes_back(app):
    ready(app)
    app.key(Qt.Key.Key_Escape)
    assert app.closed()
    app.module._unload()
    wait(200)
    assert app.module.window.view is None
    app.module.handle("settings")
    assert until(lambda: app["chrome"] == 1) and app["panel"] == "settings"


def test_next_and_random_work_without_opening(app):
    app.settings.set("folders", [str(app.pictures)])
    assert until(lambda: len(app.gallery.items) == 13)
    for command in ("next", "next", "random"):
        count = len(app.shown)
        app.module.handle(command)
        assert until(lambda count=count: len(app.shown) == count + 1)
    assert app.shown[0] != app.shown[1] != app.shown[2] and app.module.window is None


def shade(picture, corner, x, y):
    """The grab is in device pixels, the scene in logical ones."""
    ratio = picture.devicePixelRatio()
    return picture.pixelColor(int((corner.x() + x) * ratio), int((corner.y() + y) * ratio)).lightness() // 32


def test_icons_are_there_every_time(app):
    ready(app)
    for _ in range(3):
        wait(300)
        picture = app.module.window.view.grabWindow()
        button = app.find("settingsButton")
        corner = button.mapToScene(QPoint(0, 0)).toPoint()
        shades = {shade(picture, corner, x, 18) for x in range(9, 27)} | {shade(picture, corner, 18, y) for y in range(9, 27)}
        assert max(shades) - min(shades) >= 3
        app.key(Qt.Key.Key_Escape)
        assert app.closed()
        app.open()
