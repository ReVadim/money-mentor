from datetime import date, timedelta

from .ledger import add_transaction
from .schedule import effective_date

WINDOW_DAYS = 40
WEEKDAYS_RU = ("пн", "вт", "ср", "чт", "пт", "сб", "вс")
WEEKDAYS_EN = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")


def parse_weekdays(raw: str | None) -> frozenset[int]:
    result: set[int] = set()
    for part in (raw or "").split(","):
        part = part.strip()
        if not part:
            continue
        try:
            value = int(part)
        except ValueError:
            continue
        if 0 <= value <= 6:
            result.add(value)
    return frozenset(result)


def occurs_on(income: object, day: date) -> bool:
    dom = income["day_of_month"]
    if dom:
        return effective_date(day.year, day.month, dom) == day
    return day.weekday() in parse_weekdays(income["weekdays"])


def catch_up(conn, user_id: int, today: date, window: int = WINDOW_DAYS) -> int:
    start = today - timedelta(days=window - 1)
    incomes = conn.execute(
        "SELECT * FROM auto_incomes WHERE user_id = ? ORDER BY id", (user_id,)
    ).fetchall()
    existing = {
        (row["auto_income_id"], row["occurred_on"])
        for row in conn.execute(
            "SELECT auto_income_id, occurred_on FROM transactions "
            "WHERE user_id = ? AND type = 'income' AND auto_income_id IS NOT NULL "
            "AND occurred_on >= ?",
            (user_id, start.isoformat()),
        ).fetchall()
    }
    count = 0
    day = start
    while day <= today:
        for income in incomes:
            if not occurs_on(income, day):
                continue
            if income["created_at"][:10] >= day.isoformat():
                continue
            if (income["id"], day.isoformat()) in existing:
                continue
            add_transaction(
                conn,
                user_id,
                "income",
                income["amount"],
                day,
                note=income["name"],
                income_source_id=income["income_source_id"],
                auto_income_id=income["id"],
            )
            count += 1
        day += timedelta(days=1)
    return count


def schedule_label(income: object, lang: str) -> str:
    dom = income["day_of_month"]
    if dom:
        if lang == "en":
            return f"Monthly on day {dom}"
        return f"Каждого {dom} числа"
    names = WEEKDAYS_EN if lang == "en" else WEEKDAYS_RU
    days = sorted(parse_weekdays(income["weekdays"]))
    return ", ".join(names[d] for d in days)
