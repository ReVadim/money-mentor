from datetime import date, timedelta

from app.debits import catch_up, debited_today, process_pending


def add_fixed(conn, user_id, day, amount, created="2020-01-01 00:00:00", name="t"):
    conn.execute(
        "INSERT INTO fixed_payments (user_id, day, amount, name, created_at) "
        "VALUES (?, ?, ?, ?, ?)",
        (user_id, day, amount, name, created),
    )


def debits(conn, user_id=1):
    return conn.execute(
        "SELECT * FROM transactions WHERE user_id = ? AND type = 'debit' ORDER BY occurred_on, id",
        (user_id,),
    ).fetchall()


def test_debit_on_effective_date(auth_client):
    with auth_client.app.state.db.connect() as conn:
        add_fixed(conn, 1, 15, 43200)
        count = catch_up(conn, 1, date(2026, 12, 15))
        assert count == 2
        rows = debits(conn)
        assert len(rows) == 2
        assert {r["occurred_on"] for r in rows} == {"2026-11-15", "2026-12-15"}
        assert rows[0]["amount"] == 43200
        assert rows[0]["fixed_payment_id"] is not None

        count = catch_up(conn, 1, date(2026, 12, 15))
        assert count == 0
        assert len(debits(conn)) == 2


def test_debit_clamp_february(auth_client):
    with auth_client.app.state.db.connect() as conn:
        add_fixed(conn, 1, 29, 1000)
        add_fixed(conn, 1, 30, 2000)
        add_fixed(conn, 1, 31, 3000)
        catch_up(conn, 1, date(2026, 2, 28))
        rows = debits(conn)
        feb28 = [r for r in rows if r["occurred_on"] == "2026-02-28"]
        assert len(feb28) == 3
        assert sum(r["amount"] for r in feb28) == 6000
        assert {r["occurred_on"] for r in rows} == {
            "2026-01-29",
            "2026-01-30",
            "2026-01-31",
            "2026-02-28",
        }


def test_same_day_creation_not_debited(auth_client):
    today = date.today()
    with auth_client.app.state.db.connect() as conn:
        add_fixed(conn, 1, today.day, 5000, created=f"{today.isoformat()} 00:00:00")
        catch_up(conn, 1, today)
        assert len(debits(conn)) == 0


def test_catch_up_window(auth_client):
    today = date.today()
    with auth_client.app.state.db.connect() as conn:
        add_fixed(conn, 1, 15, 7000)
        catch_up(conn, 1, today)
        start = today - timedelta(days=39)
        expected = 0
        day = start
        while day <= today:
            if day.day == 15:
                expected += 1
            day += timedelta(days=1)
        rows = debits(conn)
        assert len(rows) == expected
        assert all(r["occurred_on"].endswith("-15") for r in rows)


def test_process_pending_multi_user(make_client):
    admin = make_client()
    admin.post(
        "/register", data={"username": "owner", "password": "secret1"}, follow_redirects=False
    )
    with admin.app.state.db.connect() as conn:
        conn.execute("INSERT INTO invite_codes (code, created_by) VALUES ('KEY1', 1)")
        add_fixed(conn, 1, 10, 9000)
    admin.post("/logout", follow_redirects=False)
    guest = make_client()
    guest.post(
        "/register",
        data={"username": "guest", "password": "secret1", "invite": "KEY1"},
        follow_redirects=False,
    )
    with guest.app.state.db.connect() as conn:
        add_fixed(conn, 2, 10, 111)
        process_pending(conn)
        rows = conn.execute(
            "SELECT user_id, amount FROM transactions WHERE type = 'debit'"
        ).fetchall()
    assert {(r["user_id"], r["amount"]) for r in rows} == {(1, 9000), (2, 111)}


def test_index_processes_missed_debits(auth_client):
    yesterday = date.today() - timedelta(days=1)
    with auth_client.app.state.db.connect() as conn:
        add_fixed(conn, 1, yesterday.day, 25000)
    page = auth_client.get("/").text
    assert ">- 50 000</p>" in page
    with auth_client.app.state.db.connect() as conn:
        rows = debits(conn)
    assert len(rows) == 2
    assert yesterday.isoformat() in {r["occurred_on"] for r in rows}


def test_debited_today_hides_today_payment(auth_client):
    today = date.today()
    db = auth_client.app.state.db
    with db.connect() as conn:
        add_fixed(conn, 1, today.day, 1000)
        catch_up(conn, 1, today)
        rows = debits(conn)
        assert today.isoformat() in {r["occurred_on"] for r in rows}

    page = auth_client.get("/").text
    assert ">- 2 000</p>" in page
    assert "Константных платежей пока нет" in page
    assert "1 000" not in page

    with db.connect() as conn:
        assert debited_today(conn, 1, today)


def test_index_after_debit_shows_next_month(auth_client):
    import pytest

    today = date.today()
    if min(today.day + 5, 28) <= today.day:
        pytest.skip("clamped day falls back onto today near month end")
    db = auth_client.app.state.db
    with db.connect() as conn:
        add_fixed(conn, 1, today.day, 1000)
        catch_up(conn, 1, today)
        add_fixed(conn, 1, min(today.day + 5, 28), 2000)
    page = auth_client.get("/").text
    assert "debit-line" in page
    assert ">- 2 000</span>" in page
    assert ">- 1 000</span>" not in page
