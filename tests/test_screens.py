"""Two screens, on Qt's offscreen platform and with a made-up Windows: nothing appears on the screen and no wallpaper changes."""

import json
import os
import subprocess
import sys
import textwrap

import pytest

from tapetium import desktop


def test_screens_are_numbered_from_left_to_right():
    found = desktop.in_order([{"id": "b", "left": 2560, "top": 0}, {"id": "a", "left": 0, "top": 0}, {"id": "c", "left": -1920, "top": 200}])
    assert [(s["id"], s["main"]) for s in found] == [("c", False), ("a", True), ("b", False)]


@pytest.mark.skipif(sys.platform != "win32", reason="asks Windows")
def test_windows_names_its_screens():
    for screen in desktop.screens():  # none at all in a session without a desktop
        assert screen["id"] and screen["width"] > 0 and screen["height"] > 0 and isinstance(screen["shown"], str)


SCRIPT = """
import json, sys, time
from pathlib import Path
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QImage
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

app = QApplication([])
app.setQuitOnLastWindowClosed(False)
from tapetium import desktop
from tapetium.main import Tapetium

pictures = Path("pictures")
pictures.mkdir()
for i in range(4):
    image = QImage(160, 100, QImage.Format.Format_RGB32)
    image.fill(QColor.fromHsv(i * 80, 220, 200))
    image.save(str(pictures / f"pic{i}.png"))
folder = str(pictures.resolve())
wall = {"left": folder + "/pic0.png", "right": folder + "/pic0.png"}   # what each screen shows
last = [folder + "/pic0.png"]                                         # what Windows answers to the old question

def put(path, _work, screen=""):
    for name in [screen] if screen else wall:
        wall[name] = path
    last[0] = "one for each" if len(set(wall.values())) > 1 else path
    return path

desktop.current_wallpaper = lambda: last[0]
desktop.screens = lambda: [{"id": n, "left": x, "top": 0, "width": 1000, "height": 700, "main": x == 0, "shown": wall[n]} for n, x in (("left", 0), ("right", 1000))]
desktop.set_wallpaper = put

def until(check, seconds=8):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        app.processEvents()
        if check():
            return True
        time.sleep(0.01)
    raise SystemExit(f"never: line {sys._getframe(1).f_lineno}")

def name(path):
    return Path(path).stem

module = Tapetium(app)
module.settings.set("folders", [folder])
until(lambda: len(module.gallery.items) == 4)
root = lambda: module.window.root()
def items(item):
    yield item
    for child in item.childItems():
        yield from items(child)
def visible(wanted):
    return any(i.objectName() == wanted and i.isVisible() for i in items(root()))
def key(k):
    QTest.keyClick(module.window.view, k)
def open_():
    module.handle("show")
    until(lambda: root().property("chrome") == 1 and root().property("arrival") == 1)
def selected():
    item = root().property("item")
    return name((item.toVariant() if hasattr(item, "toVariant") else item)["path"])
def choose(steps):
    for _ in range(steps):
        key(Qt.Key.Key_Right)
    until(lambda: module.gallery.scene(root().property("item").toVariant()["path"]) if hasattr(root().property("item"), "toVariant") else True)
    key(Qt.Key.Key_Return)
    until(lambda: not module.window.isVisible())

out = {"screens": len(app.screens())}
open_()
out["choice"] = [visible(n) for n in ("screenAll", "screen0", "screen1", "screen2")]
out["at first"] = module.gallery.screen
key(Qt.Key.Key_M); key(Qt.Key.Key_M)
out["after M twice"] = module.gallery.screen
colours = dict(module.theme.colors)
choose(2)
out["right only"] = {n: name(p) for n, p in wall.items()}
out["colours stay the main screen's"] = colours["accent"] == module.theme.colors["accent"]
open_()
out["opens on the chosen screen's picture"] = selected()
key(Qt.Key.Key_M)
out["M goes round"] = module.gallery.screen
key(Qt.Key.Key_M)
choose(1)
out["left too"] = {n: name(p) for n, p in wall.items()}
out["colours follow the main screen"] = colours["accent"] != module.theme.colors["accent"]
before = dict(module.theme.colors)
module.gallery.follow_desktop()   # Windows' own answer is no picture of ours, but nothing has changed
until(lambda: not module.gallery._jobs)
out["left alone"] = before == dict(module.theme.colors)
module.gallery.chooseScreen("gone")
out["a screen that is not there"] = module.gallery.screen
module.gallery.apply(folder + "/pic3.png")
until(lambda: set(map(name, wall.values())) == {"pic3"})
until(lambda: not module.gallery._state["screens"])
out["all again"] = name(module.gallery.current())
print(json.dumps(out))
module.stop()
"""


def run(tmp_path, screens):
    (tmp_path / "screens.json").write_text(json.dumps({"screens": [{"name": f"s{i}", "x": i * 1000, "y": 0, "width": 1000, "height": 700, "logicalDpi": 96, "logicalBaseDpi": 96, "dpr": 1}
                                                                   for i in range(screens)]}))
    (tmp_path / "trial.py").write_text(textwrap.dedent(SCRIPT))
    env = {**os.environ, "QT_QPA_PLATFORM": "offscreen:configfile=screens.json", "IUM_HOME": str(tmp_path / "ium")}
    done = subprocess.run([sys.executable, "trial.py"], env=env, cwd=tmp_path, capture_output=True, text=True, timeout=90, check=False)
    return done, json.loads(done.stdout.strip().splitlines()[-1]) if done.returncode == 0 else {}


def test_a_picture_for_each_screen(tmp_path):
    done, out = run(tmp_path, 2)
    assert done.returncode == 0, done.stdout + done.stderr
    assert "qrc:" not in done.stderr and "Error" not in done.stderr, done.stderr
    assert out == {
        "screens": 2, "choice": [True, True, True, False], "at first": "", "after M twice": "right",
        "right only": {"left": "pic0", "right": "pic2"}, "colours stay the main screen's": True,
        "opens on the chosen screen's picture": "pic2", "M goes round": "",
        "left too": {"left": "pic3", "right": "pic2"}, "colours follow the main screen": True, "left alone": True,
        "a screen that is not there": "", "all again": "pic3"}
