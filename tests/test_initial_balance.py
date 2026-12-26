from datetime import date

from app.forecast import income_averages
from app.ledger import add_transaction, balance


def test_settings_shows_initial_balance_tile_until_set(auth_client):
    page = auth_client.get("/settings").text
    assert "Начальный баланс" in page
    assert 'href="/settings/initial-balance"' in page
    main = auth_client.get("/").text
    assert "Укажите стартовую сумму баланса" in main
    assert 'href="/settings/initial-balance"' in main


def test_initial_balance_form_caption(auth_client):
    page = auth_client.get("/settings/initial-balance").text
    assert "Введите стартовую сумму баланса (сумма не учитывается в статистике)" in page
    assert 'name="amount"' in page


def test_set_initial_balance_updates_balance_and_hides_tile(auth_client):
    resp = auth_client.post(
        "/settings/initial-balance", data={"amount": "50000"}, follow_redirects=False
    )
    assert resp.status_code == 303
    assert resp.headers["location"] == "/"
    page = auth_client.get("/").text
    assert ">50 000</p>" in page
    assert "Укажите стартовую сумму баланса" not in page
    settings_page = auth_client.get("/settings").text
    assert 'href="/settings/initial-balance"' not in settings_page
    assert "Начальный баланс" not in settings_page
    resp = auth_client.get("/settings/initial-balance", follow_redirects=False)
    assert resp.status_code == 303
    assert resp.headers["location"] == "/settings"


def test_initial_balance_is_one_time(auth_client):
    auth_client.post("/settings/initial-balance", data={"amount": "1000"})
    resp = auth_client.post(
        "/settings/initial-balance", data={"amount": "999999"}, follow_redirects=False
    )
    assert resp.status_code == 303
    assert resp.headers["location"] == "/settings"
    with auth_client.app.state.db.connect() as conn:
        assert balance(conn, 1) == 1000


def test_initial_balance_not_in_statistics(auth_client):
    auth_client.post("/settings/initial-balance", data={"amount": "100000"})
    with auth_client.app.state.db.connect() as conn:
        add_transaction(conn, 1, "expense", 2000, date.today())
        assert balance(conn, 1) == 98000
        assert income_averages(conn, 1, date.today()) is None
    page = auth_client.get("/forecast").text
    assert "Прогноз становится точнее с накоплением статистики" in page


def test_initial_balance_validation(auth_client):
    for bad in ("-5", "abc", ""):
        resp = auth_client.post("/settings/initial-balance", data={"amount": bad})
        assert resp.status_code == 200
        assert "Введите целую сумму не меньше нуля" in resp.text
    with auth_client.app.state.db.connect() as conn:
        assert balance(conn, 1) == 0
    page = auth_client.get("/settings").text
    assert 'href="/settings/initial-balance"' in page


def test_initial_balance_zero_allowed(auth_client):
    resp = auth_client.post(
        "/settings/initial-balance", data={"amount": "0"}, follow_redirects=False
    )
    assert resp.status_code == 303
    page = auth_client.get("/settings").text
    assert 'href="/settings/initial-balance"' not in page


def test_initial_balance_requires_auth(make_client):
    resp = make_client().get("/settings/initial-balance", follow_redirects=False)
    assert resp.status_code == 303
    assert resp.headers["location"] == "/login"
