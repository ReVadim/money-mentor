from datetime import date

from app.forecast import (
    build_forecast,
    forecast_income,
    gauge_health,
    group_by_day,
    income_averages,
    period_days,
    scheduled_incomes,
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


def add_auto_income(
    conn, user_id, amount, day=None, weekdays="", created="2020-01-01 00:00:00", name="salary"
):
    conn.execute(
        "INSERT INTO auto_incomes (user_id, name, amount, day_of_month, weekdays, created_at) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (user_id, name, amount, day, weekdays, created),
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


def test_period_days():
    assert period_days(1) == 7
    assert period_days(2) == 14
    assert period_days(3) == 21
    assert period_days(4) == 31


def test_scheduled_income_covers_first_payment(auth_client):
    with auth_client.app.state.db.connect() as conn:
        add_auto_income(conn, 1, 25000, day=1)
        add_fixed(conn, 1, 5, 1500, name="loan")
        entries, end_balance = build_forecast(conn, 1, 0, date(2026, 12, 26), 2, None)
    entry = entries[0]
    assert entry["date"] == date(2027, 1, 5)
    assert entry["balance_before"] == 25000
    assert entry["color"] == "hsl(142, 60%, 52%)"
    assert entry["shortfall"] == 0
    assert end_balance == 25000 - 1500


def test_scheduled_income_weekdays(auth_client):
    with auth_client.app.state.db.connect() as conn:
        add_auto_income(conn, 1, 1000, weekdays="2")
        scheduled = scheduled_incomes(conn, 1, date(2026, 12, 28), 7)
    assert list(scheduled.keys()) == [date(2026, 12, 30)]
    assert scheduled[date(2026, 12, 30)] == 1000


def test_scheduled_income_skips_created_same_day(auth_client):
    with auth_client.app.state.db.connect() as conn:
        add_auto_income(conn, 1, 25000, day=1, created="2027-01-01 10:00:00")
        scheduled = scheduled_incomes(conn, 1, date(2026, 12, 26), 14)
    assert date(2027, 1, 1) not in scheduled


def test_income_averages_ignore_auto_income_transactions(auth_client):
    with auth_client.app.state.db.connect() as conn:
        add_income(conn, 1, date(2026, 11, 15), 12000)
        auto_id = conn.execute(
            "INSERT INTO auto_incomes (user_id, amount, day_of_month) VALUES (1, 85000, 15)"
        ).lastrowid
        conn.execute(
            "INSERT INTO transactions (user_id, type, amount, occurred_on, auto_income_id) "
            "VALUES (1, 'income', 85000, '2026-11-15', ?)",
            (auto_id,),
        )
        averages = income_averages(conn, 1, date(2026, 12, 15))
    assert averages[15] == 4000


def test_shortfall_example_from_spec(auth_client):
    with auth_client.app.state.db.connect() as conn:
        add_fixed(conn, 1, 2, 2800)
        add_fixed(conn, 1, 3, 2500)
        add_fixed(conn, 1, 4, 1100)
        add_fixed(conn, 1, 10, 2000)
        add_auto_income(conn, 1, 3200, day=5)
        entries, end_balance = build_forecast(conn, 1, 5000, date(2027, 1, 1), 4, None)
    assert [(e["amount"], e["shortfall"]) for e in entries] == [
        (2800, 0),
        (2500, 300),
        (1100, 1400),
        (2000, 200),
    ]
    assert entries[0]["color"] == "hsl(142, 60%, 52%)"
    assert entries[1]["color"] == "hsl(42, 68%, 52%)"
    assert entries[2]["color"] == "hsl(0, 72%, 49%)"
    assert entries[3]["color"] == "hsl(43, 68%, 52%)"
    assert end_balance == -200


def test_color_recovers_after_auto_income_covers_debt(auth_client):
    with auth_client.app.state.db.connect() as conn:
        add_fixed(conn, 1, 11, 2500, name="a")
        add_fixed(conn, 1, 15, 2000, name="b")
        add_auto_income(conn, 1, 10000, day=15)
        add_auto_income(conn, 1, 140000, day=18)
        add_fixed(conn, 1, 20, 8000, name="c")
        entries, end_balance = build_forecast(conn, 1, 0, date(2027, 1, 1), 4, None)
    by_name = {e["name"]: e for e in entries}
    assert by_name["a"]["shortfall"] == 2500
    assert by_name["a"]["color"] == "hsl(0, 68%, 52%)"
    assert by_name["b"]["shortfall"] == 0
    assert by_name["b"]["color"] == "hsl(142, 60%, 52%)"
    assert by_name["b"]["balance_before"] == 7500
    assert by_name["c"]["shortfall"] == 0
    assert by_name["c"]["color"] == "hsl(142, 60%, 52%)"
    assert by_name["c"]["balance_before"] == 145500
    assert end_balance == 145500 - 8000


def test_group_by_day_sums_amounts(auth_client):
    with auth_client.app.state.db.connect() as conn:
        add_fixed(conn, 1, 2, 9100, name="a")
        add_fixed(conn, 1, 2, 46000, name="b")
        add_fixed(conn, 1, 7, 4000, name="c")
        entries, _ = build_forecast(conn, 1, 100000, date(2027, 1, 1), 1, None)
    groups = group_by_day(entries)
    assert [(g["date"], g["amount"]) for g in groups] == [
        (date(2027, 1, 2), 55100),
        (date(2027, 1, 7), 4000),
    ]
    assert all(g["color"] == "hsl(142, 60%, 52%)" for g in groups)


def test_gauge_health_uses_scheduled_income(auth_client):
    with auth_client.app.state.db.connect() as conn:
        add_fixed(conn, 1, 5, 1500)
        add_auto_income(conn, 1, 25000, day=1)
        scheduled = scheduled_incomes(conn, 1, date(2026, 12, 26), 14)
    entries = [{"amount": 1500}]
    assert gauge_health(0, entries, None, date(2026, 12, 26), 14) is None
    health = gauge_health(0, entries, None, date(2026, 12, 26), 14, scheduled)
    assert health == 100
    assert forecast_income(None, date(2026, 12, 26), 14, scheduled) == 25000


def test_forecast_page_shows_auto_income_and_shortfall(auth_client):
    from datetime import timedelta

    today = date.today()

    def day_at(offset):
        return (today + timedelta(days=offset)).day

    auth_client.post(
        "/settings/profile",
        data={
            "forecast_weeks": "4",
            "language": "ru",
            "timezone": "Europe/Moscow",
            "theme": "light",
            "theme_day_from": "07:00",
            "theme_day_to": "21:30",
        },
        follow_redirects=False,
    )
    auth_client.post("/add", data={"amount": "5000"})
    with auth_client.app.state.db.connect() as conn:
        add_fixed(conn, 1, day_at(2), 2800, name="a")
        add_fixed(conn, 1, day_at(3), 2500, name="b")
        add_fixed(conn, 1, day_at(4), 1100, name="c")
        add_auto_income(conn, 1, 3200, day=day_at(5))
        add_fixed(conn, 1, day_at(8), 2000, name="d")
    page = auth_client.get("/forecast").text
    assert '<div class="fx-need">~300 ₽</div>' in page
    assert '<div class="fx-need">~1 400 ₽</div>' in page
    assert '<div class="fx-need">~200 ₽</div>' in page
    assert "+300 ₽" not in page
    assert "fx-row-deficit" in page
    assert "Ожидаемый приход" in page
    assert "3 200 ₽" in page
    assert "1 месяц" in page
    assert "Прогноз становится точнее с накоплением статистики" in page


def test_month_period_dedupes_repeat_occurrence_in_short_month(auth_client):
    with auth_client.app.state.db.connect() as conn:
        add_fixed(conn, 1, 1, 1000, name="first")
        add_fixed(conn, 1, 25, 2000, name="mid")
        add_fixed(conn, 1, 31, 3000, name="end")
        entries, _ = build_forecast(conn, 1, 100000, date(2027, 2, 1), 4, None)
    assert [(e["date"], e["name"]) for e in entries] == [
        (date(2027, 2, 1), "first"),
        (date(2027, 2, 25), "mid"),
        (date(2027, 2, 28), "end"),
    ]


def test_month_period_shows_clamped_payments_each_once(auth_client):
    with auth_client.app.state.db.connect() as conn:
        add_fixed(conn, 1, 29, 100, name="a")
        add_fixed(conn, 1, 30, 200, name="b")
        add_fixed(conn, 1, 31, 300, name="c")
        entries, _ = build_forecast(conn, 1, 100000, date(2027, 2, 1), 4, None)
    assert [(e["date"], e["amount"]) for e in entries] == [
        (date(2027, 2, 28), 100),
        (date(2027, 2, 28), 200),
        (date(2027, 2, 28), 300),
    ]
    groups = group_by_day(entries)
    assert [(g["date"], g["amount"]) for g in groups] == [(date(2027, 2, 28), 600)]


def test_forecast_page_no_stats_note(auth_client):
    page = auth_client.get("/forecast").text
    assert "Прогноз становится точнее с накоплением статистики" in page
    assert "после первого полного месяца" not in page
