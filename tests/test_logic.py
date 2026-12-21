import json
import re
from datetime import datetime
from pathlib import Path

import pytest
from iumkit.palette import DEFAULT, KEYS

from tapetium import export, schedule
from tapetium.library import pretty_name

HERE = Path(__file__).resolve().parent.parent / "src" / "tapetium"


@pytest.mark.parametrize("clock, part, key", [("2026-12-17 06:00", "morning", "2026-12-17 morning"), ("2026-12-17 10:59", "morning", "2026-12-17 morning"),
                                              ("2026-12-17 11:00", "day", "2026-12-17 day"), ("2026-12-17 23:30", "night", "2026-12-17 night"),
                                              ("2026-12-18 05:59", "night", "2026-12-17 night")])
def test_part_of_day(clock, part, key):
    assert schedule.current(datetime.fromisoformat(clock), schedule.DEFAULT_STARTS) == (part, key)


def test_night_may_start_after_midnight():
    starts = ["07:00", "12:00", "19:00", "01:00"]
    assert schedule.valid_starts(starts)
    assert schedule.current(datetime(2026, 12, 18, 0, 30), starts) == ("evening", "2026-12-17 evening")
    assert schedule.current(datetime(2026, 12, 18, 2, 0), starts) == ("night", "2026-12-18 night")


def test_bad_times_are_refused():
    for starts in (["06:00"] * 4, ["06:00", "11:00", "10:00", "22:00"], ["06:00", "11:00", "18:00"], ["6", "11:00", "18:00", "22:00"], ["06:00", "11:00", "18:00", "24:00"]):
        assert not schedule.valid_starts(starts)


def test_pictures_take_turns():
    picks = [schedule.pick(["a", "b", "c"], f"2026-12-{day} night") for day in (17, 18, 19, 20)]
    assert sorted(picks[:3]) == ["a", "b", "c"] and picks[3] == picks[0]
    assert schedule.pick([], "2026-12-17 night") is None


def test_names():
    assert pretty_name("202300346-ProjectSEKAI-YoisakiKanade") == ("Yoisaki Kanade", "Project SEKAI")
    assert pretty_name("GreenTemple") == ("Green Temple", "")
    assert pretty_name("0001") == ("0001", "")
    assert pretty_name("---")[0] == "---"


@pytest.mark.parametrize("kind", export.FORMATS)
def test_exports(kind):
    text = export.render(DEFAULT, kind, 'A "name" */ \n with traps')
    if kind in ("json", "terminal"):
        data = json.loads(text)
        colors = data["colors"].values() if kind == "json" else [v for k, v in data.items() if k != "name"]
        assert all(re.fullmatch(r"#[0-9a-f]{6}", c) for c in colors)
    if kind == "css":
        assert text.count("*/") == 1
        assert all(f"--{key}: {DEFAULT[key]};" in text for key in KEYS)
    if kind == "gpl":
        assert text.startswith("GIMP Palette\nName: A") and len(text.strip().splitlines()) == 4 + len(KEYS)


def test_every_text_exists_in_every_language():
    languages = {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in (HERE / "lang").glob("*.json")}
    used = set()
    for file in (HERE / "qml").glob("*.qml"):
        used |= set(re.findall(r"(?:page|root|i18n)\.t\.(\w+)", file.read_text(encoding="utf-8")))
    used |= {"all", "favorites", *schedule.PARTS, *KEYS, "colors", "tray_open", "tray_next", "tray_random"}
    for name, texts in languages.items():
        assert not used - set(texts), name
        assert set(texts) == set(languages["en"]), name
        assert all(re.findall(r"{\w+}", texts[k]) == re.findall(r"{\w+}", languages["en"][k]) for k in texts), name
