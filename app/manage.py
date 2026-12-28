import argparse
import getpass
import secrets
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

from .config import Settings
from .db import Database
from .security import hash_password

BACKUP_KEEP = 14
DEMO_INITIAL_BALANCE = 50000
DEMO_PAYMENTS = [
    (3, 34000),
    (5, 15600),
    (12, 9100),
    (12, 46000),
    (13, 13500),
    (13, 75000),
    (14, 5100),
    (14, 10000),
    (15, 18500),
    (15, 2500),
    (15, 72900),
    (17, 43200),
    (31, 83400),
]


def ensure_demo_user(conn, settings) -> int:
    row = conn.execute(
        "SELECT id FROM users WHERE login = ?", (settings.demo_login,)
    ).fetchone()
    password_hash = hash_password(settings.demo_password)
    if row is None:
        cursor = conn.execute(
            "INSERT INTO users (login, password_hash, role, language, timezone, theme,"
            " date_format, initial_balance) VALUES (?, ?, 'user', 'ru', ?, 'light', 'dmy', ?)",
            (settings.demo_login, password_hash, settings.timezone, DEMO_INITIAL_BALANCE),
        )
        return cursor.lastrowid
    conn.execute(
        "UPDATE users SET password_hash = ?, role = 'user' WHERE id = ?",
        (password_hash, row["id"]),
    )
    return row["id"]


def wipe_user_data(conn, user_id: int) -> None:
    conn.execute("DELETE FROM transactions WHERE user_id = ?", (user_id,))
    conn.execute("DELETE FROM auto_incomes WHERE user_id = ?", (user_id,))
    conn.execute("DELETE FROM fixed_payments WHERE user_id = ?", (user_id,))
    conn.execute("DELETE FROM income_sources WHERE user_id = ?", (user_id,))


def reset_demo_user_settings(conn, user_id: int) -> None:
    conn.execute(
        "UPDATE users SET initial_balance = ?, forecast_weeks = 2, theme = 'light',"
        " theme_day_from = '07:00', theme_day_to = '21:30', date_format = 'dmy' WHERE id = ?",
        (DEMO_INITIAL_BALANCE, user_id),
    )


def seed_demo_data(conn, user_id: int) -> tuple[int, int, int]:
    conn.executemany(
        "INSERT INTO fixed_payments (user_id, day, amount, name) VALUES (?, ?, ?, ?)",
        [
            (user_id, day, amount, f"demo {i + 1}")
            for i, (day, amount) in enumerate(DEMO_PAYMENTS)
        ],
    )
    incomes, expenses = _seed_demo_history(conn, user_id)
    return len(DEMO_PAYMENTS), incomes, expenses


def main() -> None:
    parser = argparse.ArgumentParser(prog="money-mentor")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("init-db", help="create database and apply migrations")
    sub.add_parser("list-users", help="list registered users")
    sub.add_parser("create-invite", help="generate a registration invite code")
    create_admin = sub.add_parser("create-admin", help="create an administrator account")
    create_admin.add_argument("login")
    create_admin.add_argument("--password", default=None, help="password (prompted if omitted)")
    create_admin.add_argument("--email", default=None, help="admin email (optional)")
    sub.add_parser("backup", help="create a timestamped SQLite backup copy")
    sub.add_parser("reset-demo", help="recreate the demo account with fresh seeded data")
    reset = sub.add_parser("reset-password", help="set a new password for a user")
    reset.add_argument("login")
    reset.add_argument("--password", default=None, help="new password (prompted if omitted)")
    seed = sub.add_parser("seed-demo", help="insert demo fixed payments (spec test data)")
    seed.add_argument("login", help="target user login")
    args = parser.parse_args()

    settings = Settings.load()
    db = Database(settings.db_path)
    db.init()

    if args.command == "init-db":
        print(f"database ready: {settings.db_path}")
        return

    if args.command == "backup":
        print(f"backup written: {_backup(settings.data_dir, settings.db_path)}")
        return

    if args.command == "reset-demo":
        with db.connect() as conn:
            user_id = ensure_demo_user(conn, settings)
            wipe_user_data(conn, user_id)
            reset_demo_user_settings(conn, user_id)
            payments, incomes, expenses = seed_demo_data(conn, user_id)
        print(
            f"demo account {settings.demo_login} recreated:"
            f" {payments} payments, {incomes} incomes, {expenses} expenses"
        )
        return

    with db.connect() as conn:
        if args.command == "list-users":
            rows = conn.execute(
                "SELECT id, login, role, created_at FROM users ORDER BY id"
            ).fetchall()
            for row in rows:
                print(f"{row['id']:>4}  {row['login']:<24} {row['role']:<6} {row['created_at']}")
            if not rows:
                print("no users registered yet")

        elif args.command == "create-invite":
            admin = conn.execute(
                "SELECT id FROM users WHERE role = 'admin' ORDER BY id LIMIT 1"
            ).fetchone()
            if admin is None:
                sys.exit("no admin found: register the first user via /register first")
            code = secrets.token_hex(4)
            conn.execute(
                "INSERT INTO invite_codes (code, created_by) VALUES (?, ?)", (code, admin["id"])
            )
            print(f"invite code: {code}")

        elif args.command == "create-admin":
            if conn.execute("SELECT 1 FROM users WHERE login = ?", (args.login,)).fetchone():
                sys.exit(f"login already taken: {args.login}")
            if args.email and conn.execute(
                "SELECT 1 FROM users WHERE email = ?", (args.email,)
            ).fetchone():
                sys.exit(f"email already in use: {args.email}")
            password = args.password or getpass.getpass("Password: ")
            conn.execute(
                "INSERT INTO users (login, password_hash, role, language, timezone, theme,"
                " date_format, email) VALUES (?, ?, 'admin', 'ru', ?, 'light', 'dmy', ?)",
                (args.login, hash_password(password), settings.timezone, args.email),
            )
            print(f"admin created: {args.login}")

        elif args.command == "reset-password":
            user = conn.execute("SELECT id FROM users WHERE login = ?", (args.login,)).fetchone()
            if user is None:
                sys.exit(f"user not found: {args.login}")
            password = args.password or getpass.getpass("New password: ")
            conn.execute(
                "UPDATE users SET password_hash = ? WHERE id = ?",
                (hash_password(password), user["id"]),
            )
            conn.execute("DELETE FROM sessions WHERE user_id = ?", (user["id"],))
            print(f"password updated for {args.login}, all sessions revoked")

        elif args.command == "seed-demo":
            user = conn.execute("SELECT id FROM users WHERE login = ?", (args.login,)).fetchone()
            if user is None:
                sys.exit(f"user not found: {args.login}")
            existing = conn.execute(
                "SELECT COUNT(*) AS c FROM fixed_payments WHERE user_id = ?", (user["id"],)
            ).fetchone()["c"]
            if existing:
                sys.exit(f"user {args.login} already has {existing} fixed payments")
            payments, incomes, expenses = seed_demo_data(conn, user["id"])
            print(
                f"inserted {payments} demo payments,"
                f" month total: {sum(a for _, a in DEMO_PAYMENTS)}"
            )
            print(f"inserted {incomes} demo income and {expenses} demo expense transactions")


def _backup(data_dir: Path, db_path: Path) -> Path:
    backup_dir = data_dir / "backups"
    backup_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    target = backup_dir / f"app-{stamp}.db"
    counter = 1
    while target.exists():
        counter += 1
        target = backup_dir / f"app-{stamp}-{counter}.db"
    src = sqlite3.connect(db_path)
    dst = sqlite3.connect(target)
    try:
        src.backup(dst)
    finally:
        src.close()
        dst.close()
    for old in sorted(backup_dir.glob("app-*.db"))[:-BACKUP_KEEP]:
        old.unlink(missing_ok=True)
    return target


def _seed_demo_history(conn, user_id: int) -> tuple[int, int]:
    import random
    from datetime import date, timedelta

    rng = random.Random(42)
    card_id = conn.execute(
        "INSERT INTO income_sources (user_id, name, short_name, icon) VALUES (?, ?, ?, ?)",
        (user_id, "Демо-карта", "Карта", "💳"),
    ).lastrowid
    salary_id = conn.execute(
        "INSERT INTO income_sources (user_id, name, short_name, icon) VALUES (?, ?, ?, ?)",
        (user_id, "Демо-зарплата", "Зарплата", "💼"),
    ).lastrowid
    today = date.today()
    incomes: list[tuple[date, int, int, str]] = []
    expenses: list[tuple[date, int]] = []
    for back in (3, 2, 1):
        month = today.month - back
        year = today.year
        while month <= 0:
            month += 12
            year -= 1
        salary_day = date(year, month, 5)
        incomes.append((salary_day, 85000, salary_id, "Зарплата"))
        for _ in range(rng.randint(3, 6)):
            day = salary_day + timedelta(days=rng.randint(1, 20))
            if day >= today:
                continue
            incomes.append((day, rng.choice([1500, 3000, 5000, 8000, 12000]), card_id, ""))
        for _ in range(rng.randint(4, 7)):
            day = date(year, month, rng.randint(2, 25))
            if day >= today:
                continue
            expenses.append((day, rng.choice([800, 1500, 3000, 5000, 9000, 15000])))
    conn.executemany(
        "INSERT INTO transactions (user_id, type, amount, note, occurred_on,"
        " income_source_id) VALUES (?, 'income', ?, ?, ?, ?)",
        [(user_id, amount, note, day.isoformat(), src) for day, amount, src, note in incomes],
    )
    conn.executemany(
        "INSERT INTO transactions (user_id, type, amount, occurred_on) VALUES (?, 'expense', ?, ?)",
        [(user_id, amount, day.isoformat()) for day, amount in expenses],
    )
    return len(incomes), len(expenses)


if __name__ == "__main__":
    main()
