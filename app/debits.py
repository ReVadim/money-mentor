from datetime import date, timedelta

from .auto_income import catch_up as catch_up_auto_incomes
from .clock import local_today
from .ledger import add_transaction
from .schedule import effective_date

WINDOW_DAYS = 40


def _payment_created_before(payment: object, day: date) -> bool:
    return payment["created_at"][:10] < day.isoformat()


def _due_on(payments: list, day: date) -> list:
    return [p for p in payments if effective_date(day.year, day.month, p["day"]) == day]


def catch_up(conn, user_id: int, today: date, window: int = WINDOW_DAYS) -> int:
    start = today - timedelta(days=window - 1)
    payments = conn.execute(
        "SELECT * FROM fixed_payments WHERE user_id = ? ORDER BY day, id", (user_id,)
    ).fetchall()
    existing = {
        (row["fixed_payment_id"], row["occurred_on"])
        for row in conn.execute(
            "SELECT fixed_payment_id, occurred_on FROM transactions "
            "WHERE user_id = ? AND type = 'debit' AND occurred_on >= ?",
            (user_id, start.isoformat()),
        ).fetchall()
    }
    count = 0
    day = start
    while day <= today:
        for payment in _due_on(payments, day):
            if not _payment_created_before(payment, day):
                continue
            if (payment["id"], day.isoformat()) in existing:
                continue
            add_transaction(
                conn,
                user_id,
                "debit",
                payment["amount"],
                day,
                note=payment["name"],
                fixed_payment_id=payment["id"],
            )
            count += 1
        day += timedelta(days=1)
    return count


def run_for_user(conn, user_id: int, today: date) -> None:
    catch_up_auto_incomes(conn, user_id, today)
    catch_up(conn, user_id, today)


def process_pending(conn) -> None:
    users = conn.execute("SELECT id, timezone FROM users").fetchall()
    for user in users:
        run_for_user(conn, user["id"], local_today(user["timezone"]))


def debited_today(conn, user_id: int, today: date) -> bool:
    return (
        conn.execute(
            "SELECT 1 FROM transactions WHERE user_id = ? AND type = 'debit' AND occurred_on = ?",
            (user_id, today.isoformat()),
        ).fetchone()
        is not None
    )
