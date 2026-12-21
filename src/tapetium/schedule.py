"""Which part of the day it is and which picture belongs to it. No Qt in here, so it is easy to test."""

import re
from datetime import datetime, timedelta

PARTS = ("morning", "day", "evening", "night")
DEFAULT_STARTS = ["06:00", "11:00", "18:00", "22:00"]


def minutes(text: str) -> int | None:
    match = re.fullmatch(r"(\d{1,2}):(\d{2})", str(text).strip())
    if not match or int(match[1]) > 23 or int(match[2]) > 59:
        return None
    return int(match[1]) * 60 + int(match[2])


def valid_starts(starts) -> bool:
    """Four different times that follow each other through the day. The last one may be after midnight."""
    values = [minutes(s) for s in starts]
    if len(values) != len(PARTS) or None in values:
        return False
    steps = [(values[(i + 1) % 4] - values[i]) % 1440 for i in range(4)]
    return all(steps) and sum(steps) == 1440


def current(now: datetime, starts: list[str]) -> tuple[str, str]:
    """(part, key). The key names this one occurrence, such as '2026-12-17 night', also after midnight."""
    clock = now.hour * 60 + now.minute
    values = [minutes(s) for s in starts]
    behind = [(clock - value) % 1440 for value in values]
    index = behind.index(min(behind))
    day = now.date() if values[index] <= clock else now.date() - timedelta(days=1)
    return PARTS[index], f"{day.isoformat()} {PARTS[index]}"


def pick(paths: list[str], key: str) -> str | None:
    """With several pictures for one part, they take turns day by day."""
    if not paths:
        return None
    return paths[datetime.fromisoformat(key.split()[0]).toordinal() % len(paths)]
