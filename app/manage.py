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


if __name__ == "__main__":
    main()
