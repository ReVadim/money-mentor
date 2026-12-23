import argparse
import getpass
import secrets
import sys

from .config import Settings
from .db import Database
from .security import hash_password


def main() -> None:
    parser = argparse.ArgumentParser(prog="money-mentor")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("init-db", help="create database and apply migrations")
    sub.add_parser("list-users", help="list registered users")
    sub.add_parser("create-invite", help="generate a registration invite code")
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
            demo = [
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
            conn.executemany(
                "INSERT INTO fixed_payments (user_id, day, amount, name) VALUES (?, ?, ?, ?)",
                [
                    (user["id"], day, amount, f"demo {i + 1}")
                    for i, (day, amount) in enumerate(demo)
                ],
            )
            print(f"inserted {len(demo)} demo payments, month total: {sum(a for _, a in demo)}")


if __name__ == "__main__":
    main()
