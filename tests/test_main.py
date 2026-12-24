from datetime import date, timedelta

from app.ledger import add_transaction, balance
from app.routers.templates import RU_MONTHS
from app.schedule import effective_date


def test_balance_sums_all_transaction_types(auth_client):
    db = auth_client.app.state.db
    with db.connect() as conn:
        add_transaction(conn, 1, "income", 10000, date(2026, 12, 1), source="card")
        add_transaction(conn, 1, "expense", 3000, date(2026, 12, 2))
        add_transaction(conn, 1, "debit", 2000, date(2026, 12, 3))
        assert balance(conn, 1) == 5000


def _add_upcoming(auth_client, add_payment, offset_days, amount):
    today = date.today()
    target = today + timedelta(days=offset_days)
    day = min(target.day, 28)
    add_payment(auth_client, day, amount)
    return effective_date(target.year, target.month, day)


def test_main_screen_zero_balance_no_payments(auth_client):
    page = auth_client.get("/").text
    assert "0 ₽" in page
    assert "frame-ok" in page
    assert "Константных платежей пока нет" in page


def test_main_screen_zero_balance_with_upcoming(auth_client, add_payment):
    occ = _add_upcoming(auth_client, add_payment, 2, 1000)
    page = auth_client.get("/").text
    assert "frame-bad" in page
    assert f"{occ.day} {RU_MONTHS[occ.month - 1]} - 1 000 ₽" in page
    assert "color: hsl(0, 68%, 52%)" in page


def test_main_screen_positive_green(auth_client, add_payment):
    auth_client.post("/add", data={"amount": "29400"})
    occ = _add_upcoming(auth_client, add_payment, 3, 1000)
    page = auth_client.get("/").text
    assert "29 400 ₽" in page
    assert "frame-ok" in page
    assert f"{occ.day} {RU_MONTHS[occ.month - 1]} - 1 000 ₽" in page


def test_main_screen_negative_debt(auth_client, add_payment):
    auth_client.post("/add", data={"amount": "5000"})
    auth_client.post("/minus", data={"amount": "7000"})
    page = auth_client.get("/").text
    assert "frame-debt" in page
    assert "- 2 000 ₽" in page
    assert "Задолженность" in page


def test_upcoming_uncovered_red(auth_client, add_payment):
    occ = _add_upcoming(auth_client, add_payment, 3, 15600)
    page = auth_client.get("/").text
    assert f"{occ.day} {RU_MONTHS[occ.month - 1]} - 15 600 ₽" in page
    assert "color: hsl(0, 68%, 52%)" in page


def test_upcoming_covered_green(auth_client, add_payment):
    auth_client.post("/add", data={"amount": "30000"})
    occ = _add_upcoming(auth_client, add_payment, 3, 15600)
    page = auth_client.get("/").text
    assert f"{occ.day} {RU_MONTHS[occ.month - 1]} - 15 600 ₽" in page
    assert "color: hsl(142, 60%, 52%)" in page


def test_debit_column_shows_multiple_payments(auth_client, add_payment):
    first = _add_upcoming(auth_client, add_payment, 1, 1000)
    second = _add_upcoming(auth_client, add_payment, 4, 2000)
    page = auth_client.get("/").text
    first_line = f"{first.day} {RU_MONTHS[first.month - 1]} - 1 000 ₽"
    second_line = f"{second.day} {RU_MONTHS[second.month - 1]} - 2 000 ₽"
    assert first_line in page
    assert second_line in page
    assert page.index(first_line) < page.index(second_line)


def test_debit_column_respects_forecast_weeks(auth_client, add_payment):
    import pytest

    auth_client.post(
        "/settings/profile",
        data={
            "forecast_weeks": "1",
            "language": "ru",
            "timezone": "Europe/Moscow",
            "theme": "dark",
            "theme_day_from": "07:00",
            "theme_day_to": "21:30",
        },
        follow_redirects=False,
    )
    near = _add_upcoming(auth_client, add_payment, 1, 1000)
    far = _add_upcoming(auth_client, add_payment, 10, 3000)
    if near == far or near < date.today():
        pytest.skip("ambiguous dates around month boundary")
    page = auth_client.get("/").text
    assert f"{near.day} {RU_MONTHS[near.month - 1]} - 1 000 ₽" in page
    assert f"{far.day} {RU_MONTHS[far.month - 1]} - 3 000 ₽" not in page


def test_debit_column_retro_protected(auth_client, add_payment):
    import pytest

    today = date.today()
    if today.day < 2:
        pytest.skip("needs yesterday within the same month")
    add_payment(auth_client, today.day - 1, 9999)
    page = auth_client.get("/").text
    assert "9 999 ₽" not in page
