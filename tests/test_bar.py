"""Tapetium inside a host, on Qt's offscreen platform: nothing appears on the screen."""

import json
import os
import subprocess
import sys
import textwrap

from iumkit.manifest import Manifest

from tapetium.main import HERE


def test_manifest_can_be_hosted_and_brings_no_bar_piece():
    manifest = Manifest.load(HERE / "module.json")
    assert manifest.entry == "tapetium.main:Tapetium"
    assert not manifest.bar  # the gallery opens with its shortcut; the bar needs no button for it


def test_inside_a_host(tmp_path):
    (tmp_path / "pictures").mkdir()
    script = tmp_path / "offscreen.py"
    script.write_text(textwrap.dedent(f"""
        import json
        from PySide6.QtGui import QGuiApplication
        app = QGuiApplication([])
        from iumkit.store import write_json
        from iumkit.paths import module_root
        from iumkit.theme import Theme
        write_json(module_root("tapetium") / "settings.json", {{"folders": [{str(tmp_path / "pictures")!r}]}})
        from tapetium.main import HERE, Tapetium

        class Host:
            theme = Theme()

        host = Host()
        module = Tapetium(app, host=host)
        context = module.piece_context()
        print(json.dumps({{"tray": module.tray is None, "theme": module.theme is host.theme, "context": sorted(context)}}))
        module.stop()
    """))
    env = {**os.environ, "QT_QPA_PLATFORM": "offscreen", "IUM_HOME": str(tmp_path / "ium")}
    done = subprocess.run([sys.executable, str(script)], env=env, capture_output=True, text=True, timeout=60, check=False)
    assert done.returncode == 0, done.stderr
    result = json.loads(done.stdout.strip().splitlines()[-1])
    assert result["tray"] and result["theme"], result
    assert {"theme", "i18n", "settings", "module"} <= set(result["context"])
