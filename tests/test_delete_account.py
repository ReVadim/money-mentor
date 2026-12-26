def _register(client, username):
    resp = client.post(
        "/register", data={"username": username, "password": "secret1"}, follow_redirects=False
    )
    assert resp.status_code == 303


def test_delete_account_requires_auth(make_client):
    resp = make_client().get("/settings/delete-account", follow_redirects=False)
    assert resp.status_code == 303


def test_delete_link_on_settings(auth_client):
    page = auth_client.get("/settings").text
    assert 'href="/settings/delete-account"' in page
    assert "Удалить аккаунт" in page


def test_delete_page_warning(auth_client):
    page = auth_client.get("/settings/delete-account").text
    assert "Вся информация будет удалена" in page
    assert "data-delete-confirm" in page
    assert "data-delete-btn" in page
    assert "disabled" in page


def test_delete_wrong_word_rejected(auth_client):
    resp = auth_client.post(
        "/settings/delete-account", data={"confirm": "да"}, follow_redirects=False
    )
    assert resp.status_code == 400
    page = auth_client.get("/settings/delete-account").text
    assert "Удалить аккаунт" in page
    with auth_client.app.state.db.connect() as conn:
        user = conn.execute("SELECT * FROM users WHERE id = 1").fetchone()
    assert user is not None


def test_delete_account_removes_everything(make_client):
    client = make_client()
    _register(client, "owner")
    client.post("/payments", data={"day": "10", "amount": "5000", "name": "demo"})
    client.post("/add", data={"amount": "10000"})
    resp = client.post(
        "/settings/delete-account", data={"confirm": "удалить"}, follow_redirects=False
    )
    assert resp.status_code == 303
    assert resp.headers["location"] == "/login"
    with client.app.state.db.connect() as conn:
        assert conn.execute("SELECT COUNT(*) AS c FROM users").fetchone()["c"] == 0
        assert conn.execute("SELECT COUNT(*) AS c FROM sessions").fetchone()["c"] == 0
        assert conn.execute("SELECT COUNT(*) AS c FROM transactions").fetchone()["c"] == 0
        assert conn.execute("SELECT COUNT(*) AS c FROM fixed_payments").fetchone()["c"] == 0
        assert conn.execute("SELECT COUNT(*) AS c FROM income_sources").fetchone()["c"] == 0
    login_again = client.post("/login", data={"username": "owner", "password": "secret1"})
    assert "Неверный логин или пароль" in login_again.text


def test_delete_english_word(make_client):
    client = make_client()
    _register(client, "owner")
    client.post(
        "/settings/profile",
        data={
            "forecast_weeks": "2",
            "language": "en",
            "timezone": "Europe/Moscow",
            "theme": "dark",
            "theme_day_from": "07:00",
            "theme_day_to": "21:30",
        },
    )
    resp = client.post(
        "/settings/delete-account", data={"confirm": "delete"}, follow_redirects=False
    )
    assert resp.status_code == 303
    with client.app.state.db.connect() as conn:
        assert conn.execute("SELECT COUNT(*) AS c FROM users").fetchone()["c"] == 0


def test_used_invite_survives_deletion(make_client):
    client = make_client()
    _register(client, "owner")
    second = make_client()
    with client.app.state.db.connect() as conn:
        conn.execute("INSERT INTO invite_codes (code, created_by) VALUES ('INV22222', 1)")
    second.post(
        "/register", data={"username": "second", "password": "secret2", "invite": "INV22222"}
    )
    resp = second.post(
        "/settings/delete-account", data={"confirm": "удалить"}, follow_redirects=False
    )
    assert resp.status_code == 303
    with client.app.state.db.connect() as conn:
        row = conn.execute("SELECT * FROM invite_codes WHERE code = 'INV22222'").fetchone()
        users = conn.execute("SELECT COUNT(*) AS c FROM users").fetchone()["c"]
    assert row is not None
    assert row["used_by"] is None
    assert users == 1


def test_created_invite_removed_with_admin(make_client):
    client = make_client()
    _register(client, "owner")
    with client.app.state.db.connect() as conn:
        conn.execute("INSERT INTO invite_codes (code, created_by) VALUES ('FRESH999', 1)")
    client.post("/settings/delete-account", data={"confirm": "удалить"})
    with client.app.state.db.connect() as conn:
        row = conn.execute("SELECT * FROM invite_codes WHERE code = 'FRESH999'").fetchone()
    assert row is None


def test_next_registration_becomes_admin(make_client):
    client = make_client()
    _register(client, "owner")
    client.post("/settings/delete-account", data={"confirm": "удалить"})
    _register(client, "second")
    with client.app.state.db.connect() as conn:
        role = conn.execute("SELECT role FROM users WHERE login = 'second'").fetchone()
    assert role["role"] == "admin"


def test_auto_income_deleted_with_user(make_client):
    client = make_client()
    _register(client, "owner")
    client.post(
        "/auto-income",
        data={
            "name": "Зарплата",
            "amount": "5000",
            "source_id": "",
            "schedule_mode": "month",
            "day": "5",
        },
    )
    client.post("/settings/delete-account", data={"confirm": "удалить"})
    with client.app.state.db.connect() as conn:
        assert conn.execute("SELECT COUNT(*) AS c FROM auto_incomes").fetchone()["c"] == 0


def test_settings_tile_title_erase_delete(auth_client):
    page = auth_client.get("/settings").text
    assert "Стереть / Удалить аккаунт" in page


def test_reset_stats_page_warning_and_buttons(auth_client):
    page = auth_client.get("/settings/delete-account").text
    assert "Стереть статистику" in page
    assert 'action="/settings/reset-stats"' in page
    assert ">Стереть</button>" in page
    assert ">Отмена</a>" in page
    assert "безвозвратно" in page


def test_reset_stats_clears_operations_keeps_setup(auth_client):
    from datetime import date

    from app.ledger import balance

    auth_client.post("/settings/initial-balance", data={"amount": "10000"})
    auth_client.post("/add", data={"amount": "5000"})
    auth_client.post("/minus", data={"amount": "2000"})
    today = date.today()
    db = auth_client.app.state.db
    with db.connect() as conn:
        conn.execute(
            "INSERT INTO fixed_payments (user_id, day, amount, name, created_at) "
            "VALUES (1, ?, 1000, 'p', '2020-01-01 00:00:00')",
            (today.day,),
        )
        conn.execute(
            "INSERT INTO auto_incomes (user_id, name, amount, day_of_month, weekdays,"
            " created_at) VALUES (1, 'sal', 25000, ?, '', '2020-01-01 00:00:00')",
            (today.day,),
        )
    auth_client.get("/")
    with db.connect() as conn:
        assert conn.execute("SELECT COUNT(*) AS c FROM transactions").fetchone()["c"] > 0
    resp = auth_client.post("/settings/reset-stats", follow_redirects=False)
    assert resp.status_code == 303
    assert resp.headers["location"] == "/settings/delete-account?reset=1"
    page = auth_client.get("/settings/delete-account?reset=1").text
    assert "Статистика стёрта" in page
    page = auth_client.get("/").text
    with db.connect() as conn:
        assert conn.execute("SELECT COUNT(*) AS c FROM transactions").fetchone()["c"] == 0
        assert balance(conn, 1) == 10000
        assert conn.execute("SELECT COUNT(*) AS c FROM fixed_payments").fetchone()["c"] == 1
        assert conn.execute("SELECT COUNT(*) AS c FROM auto_incomes").fetchone()["c"] == 1
    assert ">10 000</p>" in page
    forecast_page = auth_client.get("/forecast").text
    assert "Прогноз становится точнее с накоплением статистики" in forecast_page


def test_reset_stats_requires_auth(make_client):
    resp = make_client().post("/settings/reset-stats", follow_redirects=False)
    assert resp.status_code == 303
    assert resp.headers["location"] == "/login"
