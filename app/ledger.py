from datetime import date


def balance(conn, user_id: int) -> int:
    user = conn.execute(
        "SELECT initial_balance FROM users WHERE id = ?", (user_id,)
    ).fetchone()
    initial = user["initial_balance"] if user is not None and user["initial_balance"] else 0
    row = conn.execute(
        "SELECT COALESCE(SUM(CASE WHEN type = 'income' THEN amount ELSE -amount END), 0) AS b "
        "FROM transactions WHERE user_id = ?",
        (user_id,),
    ).fetchone()
    return initial + row["b"]


def add_transaction(
    conn,
    user_id: int,
    type_: str,
    amount: int,
    occurred_on: date,
    source: str = "",
    note: str = "",
    fixed_payment_id: int | None = None,
    income_source_id: int | None = None,
    auto_income_id: int | None = None,
) -> int:
    cursor = conn.execute(
        "INSERT INTO transactions "
        "(user_id, type, amount, source, note, occurred_on, fixed_payment_id,"
        " income_source_id, auto_income_id) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            user_id,
            type_,
            amount,
            source,
            note,
            occurred_on.isoformat(),
            fixed_payment_id,
            income_source_id,
            auto_income_id,
        ),
    )
    return cursor.lastrowid
