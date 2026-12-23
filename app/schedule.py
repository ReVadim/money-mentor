import calendar
from datetime import date


def days_in_month(year: int, month: int) -> int:
    return calendar.monthrange(year, month)[1]


def effective_day(year: int, month: int, day: int) -> int:
    return min(day, days_in_month(year, month))


def effective_date(year: int, month: int, day: int) -> date:
    return date(year, month, effective_day(year, month, day))


def upcoming(conn, user_id: int, start: date, months_ahead: int = 14):
    rows = conn.execute(
        "SELECT * FROM fixed_payments WHERE user_id = ? ORDER BY day, id", (user_id,)
    ).fetchall()
    year, month = start.year, start.month
    out = []
    for _ in range(months_ahead):
        for row in rows:
            d = effective_date(year, month, row["day"])
            if d >= start:
                out.append((d, row))
        year, month = (year + 1, 1) if month == 12 else (year, month + 1)
    out.sort(key=lambda item: (item[0], item[1]["id"]))
    return out


def next_payment(conn, user_id: int, start: date):
    occ = upcoming(conn, user_id, start)
    if not occ:
        return None
    first_date = occ[0][0]
    items = [row for d, row in occ if d == first_date]
    return first_date, items, sum(row["amount"] for row in items)
