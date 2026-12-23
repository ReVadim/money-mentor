from datetime import date

from app.clock import local_today
from app.ledger import add_transaction, balance


def test_balance_sums_all_transaction_types(auth_client):
    db = auth_client.app.state.db
    with db.connect() as conn:
        add_transaction(conn, 1, "income", 10000, date(2026, 12, 1), source="card")
        add_transaction(conn, 1, "expense", 3000, date(2026, 12, 2))
        add_transaction(conn, 1, "debit", 2000, date(2026, 12, 3))
        assert balance(conn, 1) == 5000


def test_main_screen_zero_balance_no_payments(auth_client):
    page = auth_client.get("/").text
    assert "0 ₽" in page
    assert "frame-ok" in page
    assert "Константных платежей пока нет" in page


def test_main_screen_zero_balance_with_upcoming(auth_client, add_payment):
    add_payment(auth_client, 28, 1000)
    page = auth_client.get("/").text
    assert "frame-bad" in page
    assert "upcoming-red" in page
    assert "Ближайшее списание" in page


def test_main_screen_positive_green(auth_client, add_payment):
    auth_client.post("/add", data={"amount": "29400", "source": "card"})
    add_payment(auth_client, 17, 43200)
    page = auth_client.get("/").text
    assert "29 400 ₽" in page
    assert "frame-warn" in page or "frame-ok" in page
    assert "17 —" in page


def test_main_screen_negative_debt(auth_client, add_payment):
    auth_client.post("/add", data={"amount": "5000", "source": "yandex"})
    auth_client.post("/minus", data={"amount": "7000"})
    page = auth_client.get("/").text
    assert "frame-debt" in page
    assert "- 2 000 ₽" in page
    assert "Задолженность" in page


def test_upcoming_uncovered_red(auth_client, add_payment):
    add_payment(auth_client, 5, 15600)
    page = auth_client.get("/").text
    assert "upcoming-red" in page
    assert "15 600 ₽" in page


def test_upcoming_covered_muted(auth_client, add_payment):
    auth_client.post("/add", data={"amount": "30000", "source": "card"})
    add_payment(auth_client, 5, 15600)
    page = auth_client.get("/").text
    assert "upcoming-ok" in page


def test_occurred_on_is_local_today(auth_client):
    auth_client.post("/add", data={"amount": "500", "source": "card"})
    with auth_client.app.state.db.connect() as conn:
        row = conn.execute("SELECT occurred_on FROM transactions").fetchone()
    assert row["occurred_on"] == local_today("Europe/Moscow").isoformat()
