from datetime import date

import pytest

from app.manage import main as manage_main
from app.schedule import effective_date, next_payment


@pytest.fixture
def auth_client(make_client):
    client = make_client()
    resp = client.post(
        "/register", data={"username": "owner", "password": "secret1"}, follow_redirects=False
    )
    assert resp.status_code == 303
    return client


def add_payment(client, day, amount, name=""):
    resp = client.post(
        "/payments",
        data={"day": str(day), "amount": str(amount), "name": name},
        follow_redirects=False,
    )
    assert resp.status_code == 303
    return resp


def test_effective_day_clamp():
    assert effective_date(2026, 2, 31) == date(2026, 2, 28)
    assert effective_date(2026, 2, 30) == date(2026, 2, 28)
    assert effective_date(2026, 2, 29) == date(2026, 2, 28)
    assert effective_date(2028, 2, 29) == date(2028, 2, 29)
    assert effective_date(2026, 4, 31) == date(2026, 4, 30)
    assert effective_date(2026, 6, 31) == date(2026, 6, 30)
    assert effective_date(2026, 12, 31) == date(2026, 12, 31)
    assert effective_date(2026, 1, 3) == date(2026, 1, 3)


def test_crud_flow(auth_client):
    add_payment(auth_client, 12, 9100, "credit")
    add_payment(auth_client, 12, 46000, "loan")
    add_payment(auth_client, 31, 83400, "rent")

    page = auth_client.get("/payments").text
    assert "9 100 ₽" in page
    assert "46 000 ₽" in page
    assert "428 500 ₽" not in page
    assert "138 500 ₽" in page

    with auth_client.app.state.db.connect() as conn:
        rows = conn.execute("SELECT * FROM fixed_payments ORDER BY id").fetchall()
    first = rows[0]

    page = auth_client.get(f"/payments/{first['id']}/edit").text
    assert 'value="12"' in page
    resp = auth_client.post(
        f"/payments/{first['id']}/edit",
        data={"day": "15", "amount": "5000", "name": "credit v2"},
        follow_redirects=False,
    )
    assert resp.status_code == 303
    with auth_client.app.state.db.connect() as conn:
        updated = conn.execute(
            "SELECT * FROM fixed_payments WHERE id = ?", (first["id"],)
        ).fetchone()
    assert (updated["day"], updated["amount"], updated["name"]) == (15, 5000, "credit v2")

    resp = auth_client.post(f"/payments/{first['id']}/delete", follow_redirects=False)
    assert resp.status_code == 303
    with auth_client.app.state.db.connect() as conn:
        left = conn.execute("SELECT COUNT(*) AS c FROM fixed_payments").fetchone()["c"]
    assert left == 2


def test_validation(auth_client):
    resp = auth_client.post(
        "/payments", data={"day": "32", "amount": "100"}, follow_redirects=False
    )
    assert resp.headers["location"] == "/payments?err=day"
    resp = auth_client.post("/payments", data={"day": "5", "amount": "0"}, follow_redirects=False)
    assert resp.headers["location"] == "/payments?err=amount"
    page = auth_client.get("/payments?err=day").text
    assert "от 1 до 31" in page


def test_isolation_between_users(make_client):
    admin = make_client()
    admin.post(
        "/register", data={"username": "owner", "password": "secret1"}, follow_redirects=False
    )
    admin.post(
        "/payments", data={"day": "10", "amount": "70000", "name": "secret"}, follow_redirects=False
    )

    with admin.app.state.db.connect() as conn:
        conn.execute("INSERT INTO invite_codes (code, created_by) VALUES ('KEY00001', 1)")
    admin.post("/logout", follow_redirects=False)

    guest = make_client()
    guest.post(
        "/register",
        data={"username": "guest", "password": "secret1", "invite": "KEY00001"},
        follow_redirects=False,
    )
    page = guest.get("/payments").text
    assert "70 000" not in page


def test_next_payment_logic(auth_client):
    add_payment(auth_client, 17, 43200)
    add_payment(auth_client, 3, 34000)
    add_payment(auth_client, 12, 9100)
    add_payment(auth_client, 12, 46000)

    db = auth_client.app.state.db
    with db.connect() as conn:
        nxt = next_payment(conn, 1, date(2026, 12, 1))
    assert nxt[0] == date(2026, 12, 3)
    assert nxt[2] == 34000

    with db.connect() as conn:
        nxt = next_payment(conn, 1, date(2026, 12, 4))
    assert nxt[0] == date(2026, 12, 12)
    assert nxt[2] == 55100
    assert len(nxt[1]) == 2

    with db.connect() as conn:
        nxt = next_payment(conn, 1, date(2026, 12, 18))
    assert nxt[0] == date(2027, 1, 3)
    assert nxt[2] == 34000

    with db.connect() as conn:
        assert next_payment(conn, 1, date(2026, 12, 31))[0] == date(2027, 1, 3)


def test_cli_seed_demo(make_client, auth_client, tmp_env, monkeypatch, capsys):
    monkeypatch.setattr("sys.argv", ["manage.py", "seed-demo", "owner"])
    manage_main()
    assert "428800" in capsys.readouterr().out

    page = auth_client.get("/payments").text
    assert "428 800 ₽" in page

    monkeypatch.setattr("sys.argv", ["manage.py", "seed-demo", "owner"])
    with pytest.raises(SystemExit):
        manage_main()
