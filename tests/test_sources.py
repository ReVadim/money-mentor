from app.ledger import balance


def _create_source(client, short="Карта", name="", icon="💳"):
    resp = client.post(
        "/add/source",
        data={"short_name": short, "name": name, "icon": icon},
        follow_redirects=False,
    )
    assert resp.status_code == 303
    with client.app.state.db.connect() as conn:
        return conn.execute("SELECT id FROM income_sources").fetchone()["id"]


def test_income_without_source_ok(auth_client):
    resp = auth_client.post("/add", data={"amount": "5000"}, follow_redirects=False)
    assert resp.status_code == 303
    with auth_client.app.state.db.connect() as conn:
        tx = conn.execute("SELECT * FROM transactions").fetchone()
        assert balance(conn, 1) == 5000
    assert tx["income_source_id"] is None
    assert tx["source"] == ""


def test_income_with_source(auth_client):
    sid = _create_source(auth_client)
    resp = auth_client.post(
        "/add", data={"amount": "15000", "source_id": str(sid)}, follow_redirects=False
    )
    assert resp.status_code == 303
    with auth_client.app.state.db.connect() as conn:
        tx = conn.execute("SELECT * FROM transactions").fetchone()
    assert tx["income_source_id"] == sid


def test_income_unknown_source_rejected(auth_client):
    resp = auth_client.post(
        "/add", data={"amount": "15000", "source_id": "999"}, follow_redirects=False
    )
    assert resp.headers["location"] == "/add?err=source&amount=15000"


def test_income_foreign_source_rejected(make_client):
    first = make_client()
    first.post("/register", data={"username": "alice", "password": "secret1"})
    sid = _create_source(first)
    with first.app.state.db.connect() as conn:
        conn.execute("INSERT INTO invite_codes (code, created_by) VALUES ('INV12345', 1)")
    second = make_client()
    second.post("/register", data={"username": "bob", "password": "secret2", "invite": "INV12345"})
    resp = second.post(
        "/add", data={"amount": "100", "source_id": str(sid)}, follow_redirects=False
    )
    assert resp.headers["location"] == "/add?err=source&amount=100"


def test_expense_subtracts(auth_client):
    auth_client.post("/add", data={"amount": "10000"})
    resp = auth_client.post("/minus", data={"amount": "3000"}, follow_redirects=False)
    assert resp.status_code == 303
    with auth_client.app.state.db.connect() as conn:
        tx = conn.execute("SELECT * FROM transactions WHERE type = 'expense'").fetchone()
        assert balance(conn, 1) == 7000
    assert tx["amount"] == 3000


def test_amount_validation(auth_client):
    for bad in ("", "0", "-5", "abc"):
        resp = auth_client.post("/add", data={"amount": bad}, follow_redirects=False)
        assert resp.headers["location"].startswith("/add?err=amount")
    resp = auth_client.get("/add?err=amount").text
    assert "больше нуля" in resp


def test_calc_pages_require_auth(make_client):
    anon = make_client()
    assert anon.get("/add", follow_redirects=False).status_code == 303
    assert anon.get("/minus", follow_redirects=False).status_code == 303
    assert anon.get("/add/source", follow_redirects=False).status_code == 303


def test_calc_page_lists_user_sources(auth_client):
    _create_source(auth_client, short="Зарплата", icon="💼")
    page = auth_client.get("/add").text
    assert 'data-source-id="1"' in page
    assert "Зарплата" in page
    assert "data-submit disabled" in page
    assert 'href="/add/source"' in page

    page = auth_client.get("/minus").text
    assert "data-source-id" not in page
    assert 'name="source_id"' not in page


def test_income_form_hidden_source_field(auth_client):
    page = auth_client.get("/add").text
    assert '<input type="hidden" name="source_id" data-source-input>' in page


def test_source_page_requires_auth(make_client):
    resp = make_client().get("/add/source", follow_redirects=False)
    assert resp.status_code == 303
    assert resp.headers["location"] == "/login"


def test_create_source(auth_client):
    resp = auth_client.post(
        "/add/source",
        data={"short_name": "Аренда", "name": "Квартира в найм", "icon": "🏠"},
        follow_redirects=False,
    )
    assert resp.headers["location"] == "/add"
    with auth_client.app.state.db.connect() as conn:
        row = conn.execute("SELECT * FROM income_sources").fetchone()
    assert (row["short_name"], row["name"], row["icon"]) == ("Аренда", "Квартира в найм", "🏠")


def test_create_source_validation(auth_client):
    resp = auth_client.post(
        "/add/source", data={"short_name": "", "icon": "💳"}, follow_redirects=False
    )
    assert resp.headers["location"] == "/add/source?err=short"

    resp = auth_client.post(
        "/add/source", data={"short_name": "о" * 13, "icon": "💳"}, follow_redirects=False
    )
    assert resp.headers["location"] == "/add/source?err=short"

    resp = auth_client.post(
        "/add/source", data={"short_name": "ок", "icon": "<script>"}, follow_redirects=False
    )
    assert resp.headers["location"] == "/add/source?err=invalid"

    resp = auth_client.post(
        "/add/source",
        data={"short_name": "ок", "name": "н" * 41, "icon": "💳"},
        follow_redirects=False,
    )
    assert resp.headers["location"] == "/add/source?err=invalid"


def test_sources_listed_and_deleted(auth_client):
    sid = _create_source(auth_client, short="Карта")
    page = auth_client.get("/add/source").text
    assert "Карта" in page
    assert 'value="1"' in page

    resp = auth_client.post(
        "/add/source/delete", data={"source_id": str(sid)}, follow_redirects=False
    )
    assert resp.headers["location"] == "/add/source"
    with auth_client.app.state.db.connect() as conn:
        assert conn.execute("SELECT COUNT(*) AS c FROM income_sources").fetchone()["c"] == 0


def test_delete_source_keeps_transaction(auth_client):
    sid = _create_source(auth_client)
    auth_client.post("/add", data={"amount": "7000", "source_id": str(sid)})
    auth_client.post("/add/source/delete", data={"source_id": str(sid)})
    with auth_client.app.state.db.connect() as conn:
        tx = conn.execute("SELECT * FROM transactions").fetchone()
        assert balance(conn, 1) == 7000
    assert tx["income_source_id"] is None


def test_icon_choices_include_taxi_and_green_card(auth_client):
    page = auth_client.get("/add/source").text
    assert "🚕" in page
    assert 'value="card_green"' in page
    assert "16a34a" in page


def test_create_source_with_taxi_and_green_card(auth_client):
    _create_source(auth_client, short="Такси", icon="🚕")
    _create_source(auth_client, short="Вторая карта", icon="card_green")
    with auth_client.app.state.db.connect() as conn:
        icons = [r["icon"] for r in conn.execute("SELECT icon FROM income_sources ORDER BY id")]
    assert icons == ["🚕", "card_green"]
    page = auth_client.get("/add").text
    assert "Такси" in page
    assert "Вторая карта" in page
    assert "<svg" in page
    history = auth_client.post(
        "/add", data={"amount": "1000", "source_id": "2"}, follow_redirects=False
    )
    assert history.status_code == 303
    page = auth_client.get("/history").text
    assert "<svg" in page
