from datetime import date

from app.auto_income import catch_up, parse_weekdays, schedule_label
from app.debits import catch_up as debits_catch_up
from app.ledger import balance


def add_auto(
    conn,
    user_id,
    amount,
    dom=None,
    weekdays="",
    created="2020-01-01 00:00:00",
    name="",
    source_id=None,
):
    conn.execute(
        "INSERT INTO auto_incomes (user_id, amount, income_source_id, day_of_month,"
        " weekdays, created_at, name) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (user_id, amount, source_id, dom, weekdays, created, name),
    )


def add_fixed(conn, user_id, day, amount, created="2020-01-01 00:00:00"):
    conn.execute(
        "INSERT INTO fixed_payments (user_id, day, amount, name, created_at) "
        "VALUES (?, ?, ?, ?, ?)",
        (user_id, day, amount, "t", created),
    )


def incomes(conn, user_id=1):
    return conn.execute(
        "SELECT * FROM transactions WHERE user_id = ? AND type = 'income' "
        "AND auto_income_id IS NOT NULL ORDER BY occurred_on, id",
        (user_id,),
    ).fetchall()


def test_parse_weekdays():
    assert parse_weekdays("0,2,4") == {0, 2, 4}
    assert parse_weekdays("6") == {6}
    assert parse_weekdays("") == set()
    assert parse_weekdays("8,x") == set()


def test_monthly_occurrences_and_clamp(auth_client):
    with auth_client.app.state.db.connect() as conn:
        add_auto(conn, 1, 50000, dom=31)
        catch_up(conn, 1, date(2026, 12, 31))
        rows = incomes(conn)
    assert {r["occurred_on"] for r in rows} == {"2026-11-30", "2026-12-31"}
    assert all(r["amount"] == 50000 for r in rows)


def test_weekdays_schedule_daily_and_idempotent(auth_client):
    with auth_client.app.state.db.connect() as conn:
        add_auto(conn, 1, 100, weekdays="0,1,2,3,4,5,6")
        count = catch_up(conn, 1, date.today())
        assert count == 40
        assert catch_up(conn, 1, date.today()) == 0


def test_weekdays_subset_only(auth_client):
    today = date.today()
    with auth_client.app.state.db.connect() as conn:
        add_auto(conn, 1, 100, weekdays="6")
        catch_up(conn, 1, today)
        rows = incomes(conn)
    assert rows
    for row in rows:
        assert date.fromisoformat(row["occurred_on"]).weekday() == 6


def test_idempotency_and_window(auth_client):
    today = date.today()
    with auth_client.app.state.db.connect() as conn:
        add_auto(conn, 1, 500, weekdays="0,1,2,3,4,5,6")
        catch_up(conn, 1, today, window=10)
        total = conn.execute("SELECT COUNT(*) AS c FROM transactions").fetchone()["c"]
        assert total == 10
        catch_up(conn, 1, today, window=10)
        assert conn.execute("SELECT COUNT(*) AS c FROM transactions").fetchone()["c"] == 10


def test_retro_protection(auth_client):
    today = date.today()
    with auth_client.app.state.db.connect() as conn:
        add_auto(conn, 1, 500, weekdays="0,1,2,3,4,5,6", created=today.isoformat() + " 10:00")
        catch_up(conn, 1, today)
        rows = incomes(conn)
    assert len(rows) == 0


def test_income_before_debit_same_day(auth_client):
    today = date.today()
    with auth_client.app.state.db.connect() as conn:
        add_auto(conn, 1, 50000, dom=today.day)
        add_fixed(conn, 1, today.day, 43200)
        from app.debits import run_for_user

        run_for_user(conn, 1, today)
        rows = conn.execute(
            "SELECT type FROM transactions ORDER BY id",
        ).fetchall()
    assert [r["type"] for r in rows] == ["income", "income", "debit", "debit"]
    with auth_client.app.state.db.connect() as conn:
        assert balance(conn, 1) == 13600


def test_name_snapshot_not_rewritten(auth_client):
    today = date.today()
    with auth_client.app.state.db.connect() as conn:
        add_auto(conn, 1, 100, weekdays="6", name="Аренда")
        catch_up(conn, 1, today)
        conn.execute("UPDATE auto_incomes SET name = 'Зарплата' WHERE id = 1")
        rows = incomes(conn)
    assert all(r["note"] == "Аренда" for r in rows)


def test_isolation(make_client):
    first = make_client()
    first.post("/register", data={"username": "alice", "password": "secret1"})
    second = make_client()
    with first.app.state.db.connect() as conn:
        conn.execute("INSERT INTO invite_codes (code, created_by) VALUES ('INV99999', 1)")
    second.post("/register", data={"username": "bob", "password": "secret2", "invite": "INV99999"})
    resp = second.post(
        "/auto-income",
        data={
            "name": "Bob",
            "amount": "100",
            "source_id": "",
            "schedule_mode": "week",
            "weekdays": ["0"],
        },
        follow_redirects=False,
    )
    assert resp.status_code == 303
    with first.app.state.db.connect() as conn:
        alice_rows = conn.execute(
            "SELECT COUNT(*) AS c FROM auto_incomes WHERE user_id = 1"
        ).fetchone()
    assert alice_rows["c"] == 0


def test_crud_pages(auth_client):
    page = auth_client.get("/auto-income").text
    assert "Автопоступлений пока нет" in page
    assert 'action="/auto-income"' in page

    resp = auth_client.post(
        "/auto-income",
        data={
            "name": "Зарплата",
            "amount": "80000",
            "source_id": "",
            "schedule_mode": "month",
            "day": "5",
        },
        follow_redirects=False,
    )
    assert resp.status_code == 303
    page = auth_client.get("/auto-income").text
    assert "80 000 ₽" in page
    assert "Каждого 5 числа" in page
    assert "Зарплата" in page

    resp = auth_client.post(
        "/auto-income/1/edit",
        data={
            "name": "Зарплата",
            "amount": "90000",
            "source_id": "",
            "schedule_mode": "week",
            "weekdays": ["0", "3"],
        },
        follow_redirects=False,
    )
    assert resp.status_code == 303
    page = auth_client.get("/auto-income").text
    assert "90 000 ₽" in page
    assert "пн, чт" in page

    resp = auth_client.post("/auto-income/1/delete", follow_redirects=False)
    assert resp.status_code == 303
    page = auth_client.get("/auto-income").text
    assert "Автопоступлений пока нет" in page


def test_crud_validation(auth_client):
    resp = auth_client.post(
        "/auto-income",
        data={"amount": "0", "schedule_mode": "month", "day": "5"},
        follow_redirects=False,
    )
    assert resp.headers["location"] == "/auto-income?err=amount"

    resp = auth_client.post(
        "/auto-income",
        data={"amount": "100", "schedule_mode": "month", "day": "32"},
        follow_redirects=False,
    )
    assert resp.headers["location"] == "/auto-income?err=day"

    resp = auth_client.post(
        "/auto-income",
        data={"amount": "100", "schedule_mode": "week", "weekdays": []},
        follow_redirects=False,
    )
    assert resp.headers["location"] == "/auto-income?err=weekdays"

    resp = auth_client.get("/auto-income?err=weekdays").text
    assert "хотя бы один день" in resp


def test_foreign_income_edit_forbidden(make_client):
    first = make_client()
    first.post("/register", data={"username": "alice", "password": "secret1"})
    second = make_client()
    with first.app.state.db.connect() as conn:
        conn.execute("INSERT INTO invite_codes (code, created_by) VALUES ('INV88888', 1)")
    second.post("/register", data={"username": "bob", "password": "secret2", "invite": "INV88888"})
    resp = second.get("/auto-income/1/edit", follow_redirects=False)
    assert resp.headers["location"] == "/auto-income"


def test_schedule_label():
    class Row(dict):
        pass

    monthly = Row(day_of_month=5, weekdays="")
    weekly = Row(day_of_month=None, weekdays="0,6")
    assert "5" in schedule_label(monthly, "ru")
    assert schedule_label(weekly, "ru") == "пн, вс"
    assert schedule_label(weekly, "en") == "Mon, Sun"


def test_settings_tile_present(auth_client):
    page = auth_client.get("/settings").text
    assert 'href="/auto-income"' in page
    assert "Автопоступления" in page


def test_debits_catch_up_still_works(auth_client):
    with auth_client.app.state.db.connect() as conn:
        add_fixed(conn, 1, 15, 43200)
        assert debits_catch_up(conn, 1, date(2026, 12, 15)) == 2


def test_income_form_layout(auth_client):
    page = auth_client.get("/auto-income").text
    assert "data-schedule-form" in page
    assert 'class="ai-row"' in page
    assert 'class="ai-schedule-row"' in page
    assert 'class="ai-modes"' in page
    assert 'id="ai-amount"' in page
    assert 'id="ai-source"' in page
    assert 'id="ai-day"' in page


def test_edit_form_layout(auth_client):
    import re

    auth_client.post(
        "/auto-income",
        data={
            "name": "Зарплата",
            "amount": "80000",
            "source_id": "",
            "schedule_mode": "week",
            "weekdays": ["0"],
        },
        follow_redirects=False,
    )
    page = re.sub(r"\s+", " ", auth_client.get("/auto-income/1/edit").text)
    assert "data-schedule-form" in page
    assert 'class="ai-row"' in page
    assert 'class="ai-modes"' in page
    assert 'value="week" checked' in page


def test_auto_income_form_defaults(auth_client):
    page = auth_client.get("/auto-income").text
    assert '<option value="">- без источника -</option>' in page
    assert 'name="name" type="text" maxlength="60" placeholder="-" value=""' in page
