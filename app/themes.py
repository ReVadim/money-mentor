import re
from datetime import datetime, time
from zoneinfo import ZoneInfo

TIME_RE = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")
THEMES = ("dark", "light", "auto")

THEME_COLORS = {"dark": "#10151c", "light": "#f5f7fa"}


def valid_time(value: str | None) -> bool:
    return bool(value and TIME_RE.match(value))


def _minutes(value: str) -> int:
    hours, minutes = value.split(":")
    return int(hours) * 60 + int(minutes)


def valid_day_window(day_from: str | None, day_to: str | None) -> bool:
    return valid_time(day_from) and valid_time(day_to) and _minutes(day_from) < _minutes(day_to)


def _parse(value: str | None, fallback: time) -> time:
    if valid_time(value):
        hours, minutes = value.split(":")
        return time(int(hours), int(minutes))
    return fallback


def resolve_theme(theme: str | None, day_from: str | None, day_to: str | None, now: time) -> str:
    if theme == "dark":
        return "dark"
    if theme != "auto":
        return "light"
    start = _parse(day_from, time(7, 0))
    end = _parse(day_to, time(21, 30))
    if start == end:
        return "dark"
    if start < end:
        return "light" if start <= now < end else "dark"
    return "light" if now >= start or now < end else "dark"


def theme_state(user) -> dict:
    mode = user["theme"] if user["theme"] in THEMES else "light"
    day_from = user["theme_day_from"] if valid_time(user["theme_day_from"]) else "07:00"
    day_to = user["theme_day_to"] if valid_time(user["theme_day_to"]) else "21:30"
    now = datetime.now(ZoneInfo(user["timezone"])).time()
    return {
        "theme": resolve_theme(mode, day_from, day_to, now),
        "mode": mode,
        "day_from": day_from,
        "day_to": day_to,
    }


def empty_theme_state() -> dict:
    return {"theme": "light", "mode": "light", "day_from": "07:00", "day_to": "21:30"}
