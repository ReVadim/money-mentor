from datetime import date, timedelta

from .auto_income import occurs_on
from .indicators import forecast_color, state_for
from .schedule import effective_date

MONTHS_BACK = 3
PERIOD_DAYS = {1: 7, 2: 14, 3: 21, 4: 31}


def period_days(period: int) -> int:
    return PERIOD_DAYS.get(period, 14)


def _first_of_month(today: date, back: int) -> date:
    year, month = today.year, today.month
    month -= back
    while month <= 0:
        month += 12
        year -= 1
    return date(year, month, 1)


def income_averages(conn, user_id: int, today: date, months: int = MONTHS_BACK):
    start = _first_of_month(today, months)
    end = _first_of_month(today, 0) - timedelta(days=1)
    rows = conn.execute(
        "SELECT occurred_on, SUM(amount) AS s FROM transactions "
        "WHERE user_id = ? AND type = 'income' AND auto_income_id IS NULL "
        "AND occurred_on >= ? AND occurred_on <= ? "
        "GROUP BY occurred_on",
        (user_id, start.isoformat(), end.isoformat()),
    ).fetchall()
    if not rows:
        return None
    per_month_day: dict[tuple[str, int], int] = {}
    for row in rows:
        key = (row["occurred_on"][:7], int(row["occurred_on"][8:10]))
        per_month_day[key] = per_month_day.get(key, 0) + row["s"]
    totals: dict[int, int] = {}
    for (_, day_num), total in per_month_day.items():
        totals[day_num] = totals.get(day_num, 0) + total
    return {day_num: round(total / months) for day_num, total in totals.items()}


def scheduled_incomes(conn, user_id: int, start: date, days: int) -> dict[date, int]:
    rows = conn.execute(
        "SELECT * FROM auto_incomes WHERE user_id = ? ORDER BY id", (user_id,)
    ).fetchall()
    result: dict[date, int] = {}
    for offset in range(days):
        day = start + timedelta(days=offset)
        total = sum(
            row["amount"]
            for row in rows
            if row["created_at"][:10] < day.isoformat() and occurs_on(row, day)
        )
        if total:
            result[day] = total
    return result


def build_forecast(
    conn, user_id: int, balance_value: int, start: date, weeks: int, averages, scheduled=None
):
    days = period_days(weeks)
    if scheduled is None:
        scheduled = scheduled_incomes(conn, user_id, start, days)
    payments = conn.execute(
        "SELECT * FROM fixed_payments WHERE user_id = ? ORDER BY day, id", (user_id,)
    ).fetchall()
    projected = balance_value
    went_negative = False
    shown: set[int] = set()
    entries = []
    for offset in range(days):
        day = start + timedelta(days=offset)
        projected += (averages or {}).get(day.day, 0)
        projected += scheduled.get(day, 0)
        due = [
            payment
            for payment in payments
            if payment["id"] not in shown
            and effective_date(day.year, day.month, payment["day"]) == day
            and payment["created_at"][:10] < day.isoformat()
        ]
        if not due:
            continue
        day_color = forecast_color(projected, sum(p["amount"] for p in due), went_negative)
        for payment in due:
            shown.add(payment["id"])
            state = state_for(projected, payment["amount"])
            entries.append(
                {
                    "date": day,
                    "name": payment["name"],
                    "amount": payment["amount"],
                    "balance_before": projected,
                    "color": forecast_color(projected, payment["amount"], went_negative),
                    "kind": state["kind"],
                    "shortfall": max(0, payment["amount"] - projected),
                    "day_color": day_color,
                }
            )
            projected -= payment["amount"]
            if projected < 0:
                went_negative = True
    return entries, projected


def group_by_day(entries: list) -> list[dict]:
    groups: list[dict] = []
    for entry in entries:
        if groups and groups[-1]["date"] == entry["date"]:
            groups[-1]["amount"] += entry["amount"]
        else:
            groups.append(
                {
                    "date": entry["date"],
                    "amount": entry["amount"],
                    "color": entry["day_color"],
                }
            )
    return groups


def forecast_income(averages, start: date, days: int, scheduled=None) -> int:
    total = sum((scheduled or {}).values())
    if averages is None:
        return total
    return total + sum(averages.get((start + timedelta(days=i)).day, 0) for i in range(days))


def gauge_health(
    balance_value: int, entries: list, averages, start: date, days: int, scheduled=None
):
    if averages is None and not scheduled:
        return None
    total_debits = sum(entry["amount"] for entry in entries)
    if total_debits == 0:
        return 100
    income = forecast_income(averages, start, days, scheduled)
    health = (balance_value + income) * 100 / total_debits
    return max(0, min(100, round(health)))
