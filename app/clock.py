from datetime import datetime
from zoneinfo import ZoneInfo


def local_today(tz_name: str):
    return datetime.now(ZoneInfo(tz_name)).date()
