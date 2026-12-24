from app.ledger import balance


def test_income_requires_source(auth_client):
    resp = auth_client.post("/add", data={"amount": "5000", "source": ""}, follow_redirects=False)
    assert resp.headers["location"] == "/add?err=source&amount=5000"

    resp = auth_client.post("/add", data={"amount": "5000", "source": "cash"})
    assert "Выберите источник" in resp.text


def test_income_card(auth_client):
    resp = auth_client.post(
        "/add", data={"amount": "15000", "source": "card"}, follow_redirects=False
    )
    assert resp.status_code == 303
    db = auth_client.app.state.db
    with db.connect() as conn:
        tx = conn.execute("SELECT * FROM transactions").fetchone()
        assert balance(conn, 1) == 15000
    assert (tx["type"], tx["amount"], tx["source"]) == ("income", 15000, "card")


def test_income_yandex(auth_client):
    auth_client.post("/add", data={"amount": "11000", "source": "yandex"})
    with auth_client.app.state.db.connect() as conn:
        tx = conn.execute("SELECT * FROM transactions").fetchone()
    assert tx["source"] == "yandex"


def test_expense_subtracts(auth_client):
    auth_client.post("/add", data={"amount": "10000", "source": "card"})
    resp = auth_client.post("/minus", data={"amount": "3000"}, follow_redirects=False)
    assert resp.status_code == 303
    with auth_client.app.state.db.connect() as conn:
        tx = conn.execute("SELECT * FROM transactions WHERE type = 'expense'").fetchone()
        assert balance(conn, 1) == 7000
    assert tx["amount"] == 3000


def test_amount_validation(auth_client):
    for bad in ("", "0", "-5", "abc"):
        resp = auth_client.post(
            "/add", data={"amount": bad, "source": "card"}, follow_redirects=False
        )
        assert resp.headers["location"].startswith("/add?err=amount")
    resp = auth_client.get("/add?err=amount").text
    assert "больше нуля" in resp


def test_calc_pages_require_auth(make_client):
    anon = make_client()
    assert anon.get("/add", follow_redirects=False).status_code == 303
    assert anon.get("/minus", follow_redirects=False).status_code == 303


def test_calc_page_income_has_sources(auth_client):
    page = auth_client.get("/add").text
    assert 'data-source="card"' in page
    assert 'data-source="yandex"' in page
    assert "data-submit disabled" in page

    page = auth_client.get("/minus").text
    assert "data-source" not in page


def test_income_form_carries_source_field(auth_client):
    page = auth_client.get("/add").text
    assert '<input type="hidden" name="source" data-source-input>' in page

    page = auth_client.get("/minus").text
    assert 'name="source"' not in page
