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


def test_erase_all_page_warning_and_buttons_swapped(auth_client):
    page = auth_client.get("/settings/delete-account").text
    assert "Стереть все данные" in page
    assert "Стереть статистику" not in page
    assert "безвозвратно" in page
    assert '/settings/erase-all' in page
    section = page.split("Стереть все данные", 1)[1].split("</section>", 1)[0]
    cancel_link = '<a class="btn-primary btn-danger-solid" href="/settings">Отмена</a>'
    erase_link = '<a class="btn-small" href="/settings/erase-all">Стереть</a>'
    assert cancel_link in section
    assert erase_link in section
    assert section.index(cancel_link) < section.index(erase_link)


def test_erase_all_confirmation_page(auth_client):
    page = auth_client.get("/settings/erase-all").text
    assert "Вы уверены? Все данные будут стёрты безвозвратно" in page
    assert 'action="/settings/erase-all"' in page
    assert ">Стереть</button>" in page
    assert ">Отмена</a>" in page


def test_erase_all_requires_auth(make_client):
    resp = make_client().post("/settings/erase-all", follow_redirects=False)
    assert resp.status_code == 303
    assert resp.headers["location"] == "/login"
    resp = make_client().get("/settings/erase-all", follow_redirects=False)
    assert resp.status_code == 303


def test_erase_all_resets_to_initial_state(auth_client):
    from datetime import date

    from app.ledger import balance

    auth_client.post("/settings/initial-balance", data={"amount": "10000"})
    auth_client.post("/add", data={"amount": "5000"})
    auth_client.post("/minus", data={"amount": "2000"})
    auth_client.post(
        "/settings/profile",
        data={
            "forecast_weeks": "4",
            "language": "ru",
            "timezone": "Europe/Moscow",
            "theme": "dark",
            "theme_day_from": "08:00",
            "theme_day_to": "20:00",
            "date_format": "dm",
        },
    )
    auth_client.post(
        "/add/source",
        data={"short_name": "Карта", "name": "", "icon": "💳"},
        follow_redirects=False,
    )
    auth_client.post(
        "/auto-income",
        data={
            "name": "Зарплата",
            "amount": "25000",
            "source_id": "1",
            "schedule_mode": "month",
            "day": str(date.today().day),
        },
        follow_redirects=False,
    )
    auth_client.post(
        "/payments",
        data={"day": str(date.today().day), "amount": "1000", "name": "p"},
        follow_redirects=False,
    )
    resp = auth_client.post("/settings/erase-all", follow_redirects=False)
    assert resp.status_code == 303
    assert resp.headers["location"] == "/settings?erased=1"
    page = auth_client.get("/settings?erased=1").text
    assert "Все данные стёрты." in page
    assert 'href="/settings/initial-balance"' in page
    main = auth_client.get("/").text
    assert "Укажите стартовую сумму баланса" in main
    assert ">0</p>" in main
    db = auth_client.app.state.db
    with db.connect() as conn:
        for table in ("transactions", "fixed_payments", "auto_incomes", "income_sources"):
            count = conn.execute(f"SELECT COUNT(*) AS c FROM {table}").fetchone()["c"]
            assert count == 0, table
        user = conn.execute("SELECT * FROM users WHERE id = 1").fetchone()
        assert balance(conn, 1) == 0
    assert user["initial_balance"] is None
    assert user["forecast_weeks"] == 2
    assert user["theme"] == "light"
    assert user["date_format"] == "dmy"
    assert user["theme_day_from"] == "07:00"
    assert user["theme_day_to"] == "21:30"
    assert user["role"] == "admin"
    with db.connect() as conn:
        assert conn.execute("SELECT COUNT(*) AS c FROM users").fetchone()["c"] == 1
