from datetime import date, timedelta

from tests.test_auto_income import add_auto, add_fixed


def _income_via_calc(client, amount):
    resp = client.post("/add", data={"amount": str(amount)}, follow_redirects=False)
    assert resp.status_code == 303


def test_history_requires_auth(make_client):
    resp = make_client().get("/history", follow_redirects=False)
    assert resp.status_code == 303
    assert resp.headers["location"] == "/login"


def test_history_button_on_forecast(auth_client):
    page = auth_client.get("/forecast").text
    assert 'href="/history"' in page
    assert "История операций" in page


def test_history_default_30_days(auth_client):
    today = date.today()
    with auth_client.app.state.db.connect() as conn:
        conn.execute(
            "INSERT INTO transactions (user_id, type, amount, occurred_on) "
            "VALUES (1, 'income', 5000, ?)",
            ((today - timedelta(days=10)).isoformat(),),
        )
        conn.execute(
            "INSERT INTO transactions (user_id, type, amount, occurred_on) "
            "VALUES (1, 'income', 7000, ?)",
            ((today - timedelta(days=40)).isoformat(),),
        )
    page = auth_client.get("/history").text
    assert "5 000 ₽" in page
    assert "7 000 ₽" not in page


def test_history_filter_period(auth_client):
    today = date.today()
    with auth_client.app.state.db.connect() as conn:
        conn.execute(
            "INSERT INTO transactions (user_id, type, amount, occurred_on) "
            "VALUES (1, 'income', 5000, ?)",
            ((today - timedelta(days=10)).isoformat(),),
        )
        conn.execute(
            "INSERT INTO transactions (user_id, type, amount, occurred_on) "
            "VALUES (1, 'income', 7000, ?)",
            ((today - timedelta(days=40)).isoformat(),),
        )
    date_from = (today - timedelta(days=45)).isoformat()
    page = auth_client.get(f"/history?from={date_from}").text
    assert "5 000 ₽" in page
    assert "7 000 ₽" in page


def test_history_shows_types_and_source(auth_client):
    with auth_client.app.state.db.connect() as conn:
        conn.execute(
            "INSERT INTO income_sources (user_id, name, short_name, icon) "
            "VALUES (1, 'Карта', 'Карта', '💳')"
        )
        add_auto(conn, 1, 900, weekdays="0,1,2,3,4,5,6", name="Зарплата")
        add_fixed(conn, 1, 15, 43200)
        from app.auto_income import catch_up as auto_catch_up
        from app.debits import catch_up as debits_catch_up

        auto_catch_up(conn, 1, date.today())
        debits_catch_up(conn, 1, date.today())
        conn.execute(
            "INSERT INTO transactions (user_id, type, amount, occurred_on) "
            "VALUES (1, 'expense', 1234, ?)",
            (date.today().isoformat(),),
        )
        conn.execute(
            "INSERT INTO transactions (user_id, type, amount, occurred_on,"
            " income_source_id) VALUES (1, 'income', 5000, ?, 1)",
            (date.today().isoformat(),),
        )
    page = auth_client.get("/history").text
    assert "Пополнение" in page
    assert "Расход" in page
    assert "Списание" in page
    assert "Автопоступление" in page
    assert "Карта" in page
    assert "Зарплата" in page
    assert "43 200 ₽" in page
    assert "+ 5 000 ₽" in page
    assert "− 1 234 ₽" in page


def test_history_swap_reversed_range(auth_client):
    today = date.today()
    date_from = (today - timedelta(days=5)).isoformat()
    date_to = (today - timedelta(days=10)).isoformat()
    resp = auth_client.get(f"/history?from={date_from}&to={date_to}")
    assert resp.status_code == 200


def test_seed_demo_cli(tmp_env, make_client):
    client = make_client()
    client.post("/register", data={"username": "owner", "password": "secret1"})
    import os
    import subprocess
    import sys
    from pathlib import Path

    root = Path(__file__).resolve().parent.parent
    python = root / ".venv" / "bin" / "python"
    if not python.exists():
        python = Path(sys.executable)
    env = {**os.environ, "APP_DATA_DIR": str(tmp_env), "APP_DB_NAME": "test.db"}
    result = subprocess.run(
        [
            str(python),
            "-m",
            "app.manage",
            "seed-demo",
            "owner",
        ],
        capture_output=True,
        text=True,
        env=env,
        cwd=root,
    )
    assert result.returncode == 0, result.stderr
    with client.app.state.db.connect() as conn:
        payments = conn.execute("SELECT COUNT(*) AS c FROM fixed_payments").fetchone()["c"]
        incomes = conn.execute(
            "SELECT COUNT(*) AS c FROM transactions WHERE type = 'income'"
        ).fetchone()["c"]
        sources = conn.execute("SELECT COUNT(*) AS c FROM income_sources").fetchone()["c"]
        expenses = conn.execute(
            "SELECT COUNT(*) AS c FROM transactions WHERE type = 'expense'"
        ).fetchone()["c"]
    assert payments == 13
    assert incomes > 0
    assert sources == 2
    assert expenses > 0
