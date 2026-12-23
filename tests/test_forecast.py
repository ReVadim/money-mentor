from datetime import date

from app.forecast import (
    build_forecast,
    forecast_income,
    gauge_health,
    income_averages,
)


def add_income(conn, user_id, occurred_on, amount, source="card"):
    conn.execute(
        "INSERT INTO transactions (user_id, type, amount, source, occurred_on) "
        "VALUES (?, 'income', ?, ?, ?)",
        (user_id, amount, source, occurred_on.isoformat()),
    )


def add_fixed(conn, user_id, day, amount, created="2020-01-01 00:00:00", name="p"):
    conn.execute(
        "INSERT INTO fixed_payments (user_id, day, amount, name, created_at) "
        "VALUES (?, ?, ?, ?, ?)",
        (user_id, day, amount, name, created),
    )


def test_income_averages_three_months(auth_client):
    with auth_client.app.state.db.connect() as conn:
        add_income(conn, 1, date(2026, 9, 15), 11000)
        add_income(conn, 1, date(2026, 10, 15), 13000)
        add_income(conn, 1, date(2026, 11, 15), 12000)
        averages = income_averages(conn, 1, date(2026, 12, 15))
    assert averages[15] == 12000


def test_income_averages_zero_month_counts(auth_client):
    with auth_client.app.state.db.connect() as conn:
        add_income(conn, 1, date(2026, 10, 16), 15000)
        averages = income_averages(conn, 1, date(2026, 12, 16))
    assert averages[16] == 5000


def test_income_averages_multiple_same_day(auth_client):
    with auth_client.app.state.db.connect() as conn:
        add_income(conn, 1, date(2026, 10, 15), 5000)
        add_income(conn, 1, date(2026, 10, 15), 6000)
        add_income(conn, 1, date(2026, 11, 15), 9000)
        averages = income_averages(conn, 1, date(2026, 12, 15))
    assert averages[15] == round((11000 + 9000 + 0) / 3)


def test_income_averages_no_data(auth_client):
    with auth_client.app.state.db.connect() as conn:
        assert income_averages(conn, 1, date(2026, 12, 15)) is None


def test_income_averages_ignores_current_month(auth_client):
    with auth_client.app.state.db.connect() as conn:
        add_income(conn, 1, date(2026, 12, 10), 99999)
        averages = income_averages(conn, 1, date(2026, 12, 15))
    assert averages is None or 10 not in averages


def test_forecast_spec_scenario(auth_client):
    with auth_client.app.state.db.connect() as conn:
        add_fixed(conn, 1, 17, 43200, name="credit")
        entries, end_balance = build_forecast(conn, 1, 29400, date(2026, 12, 15), 2, None)
    entry_17 = next(e for e in entries if e["date"] == date(2026, 12, 17))
    assert entry_17["amount"] == 43200
    assert entry_17["balance_before"] == 29400
    assert entry_17["kind"] == "warn"
    assert end_balance == 29400 - 43200


def test_forecast_income_covers_payment(auth_client):
    with auth_client.app.state.db.connect() as conn:
        add_fixed(conn, 1, 17, 43200)
        entries, end_balance = build_forecast(
            conn, 1, 29400, date(2026, 12, 15), 2, {16: 15000, 17: 10000}
        )
    entry_17 = next(e for e in entries if e["date"] == date(2026, 12, 17))
    assert entry_17["balance_before"] == 29400 + 15000 + 10000
    assert entry_17["kind"] == "ok"
    assert end_balance == 29400 + 15000 + 10000 - 43200


def test_forecast_skips_future_created_payments(auth_client):
    with auth_client.app.state.db.connect() as conn:
        add_fixed(conn, 1, 22, 10000, created="2026-12-25 00:00:00")
        add_fixed(conn, 1, 20, 3000, name="old")
        entries, _ = build_forecast(conn, 1, 100000, date(2026, 12, 15), 2, None)
    assert not any(e["date"] == date(2026, 12, 22) for e in entries)
    assert any(e["date"] == date(2026, 12, 20) and e["amount"] == 3000 for e in entries)


def test_gauge_health(auth_client):
    assert gauge_health(100000, [], {1: 1000}, date(2026, 12, 1), 14) == 100
    assert gauge_health(29400, [{"amount": 43200}], None, date(2026, 12, 15), 14) is None
    health = gauge_health(29400, [{"amount": 43200}], {16: 0}, date(2026, 12, 15), 14)
    assert health == 68
    assert gauge_health(-50000, [{"amount": 1000}], {1: 100}, date(2026, 12, 1), 14) == 0


def test_forecast_income_sum(auth_client):
    assert forecast_income({3: 100, 5: 200}, date(2026, 12, 1), 7) == 300
    assert forecast_income(None, date(2026, 12, 1), 7) == 0


def test_forecast_page_renders(auth_client):
    with auth_client.app.state.db.connect() as conn:
        add_income(conn, 1, date(2026, 11, 15), 12000)
        add_fixed(conn, 1, 28, 5000, name="rent")
    page = auth_client.get("/forecast").text
    assert "Прогноз" in page
    assert "gz-green" in page
    assert "needle" in page
    assert "5 000 ₽" in page
    assert "Платежи периода" in page


def test_forecast_page_no_data(auth_client):
    page = auth_client.get("/forecast").text
    assert "нет данных" in page


def test_forecast_requires_auth(make_client):
    resp = make_client().get("/forecast", follow_redirects=False)
    assert resp.status_code == 303


def test_forecast_weeks_default(auth_client):
    with auth_client.app.state.db.connect() as conn:
        weeks = conn.execute("SELECT forecast_weeks FROM users WHERE id = 1").fetchone()[
            "forecast_weeks"
        ]
    assert weeks == 2
