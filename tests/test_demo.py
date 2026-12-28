from app.manage import main as manage_main


def _demo_login(client):
    resp = client.post("/demo-login", follow_redirects=False)
    assert resp.status_code == 303
    assert resp.headers["location"] == "/"
    assert client.get("/").status_code == 200


def test_demo_login_creates_account(make_client):
    client = make_client()
    _demo_login(client)
    with client.app.state.db.connect() as conn:
        user = conn.execute("SELECT * FROM users WHERE login = 'demo'").fetchone()
        payments = conn.execute(
            "SELECT COUNT(*) AS c FROM fixed_payments WHERE user_id = ?", (user["id"],)
        ).fetchone()["c"]
        transactions = conn.execute(
            "SELECT COUNT(*) AS c FROM transactions WHERE user_id = ?", (user["id"],)
        ).fetchone()["c"]
    assert user["role"] == "user"
    assert user["initial_balance"] == 50000
    assert payments == 13
    assert transactions > 0
    page = client.get("/").text
    assert "34 000" in page
    assert client.get("/history").status_code == 200


def test_login_page_shows_demo_button(make_client):
    page = make_client().get("/login").text
    assert "Попробовать демо" in page
    assert "/demo-login" in page


def test_demo_disabled(make_client, tmp_env):
    from app.config import Settings

    settings = Settings(
        host="testserver",
        port=80,
        timezone="Europe/Moscow",
        data_dir=tmp_env,
        db_path=tmp_env / "test.db",
        secret_key="test-secret",
        default_lang="ru",
        cookie_secure=False,
        scheduler_enabled=False,
        smtp_host="smtp.test",
        smtp_port=465,
        smtp_user="test@example.com",
        smtp_password="secret",
        smtp_from="from@example.com",
        demo_login="",
        demo_password="demo1234",
    )
    client = make_client()
    client.app.state.settings = settings
    resp = client.post("/demo-login", follow_redirects=False)
    assert resp.headers["location"] == "/login"
    assert "Попробовать демо" not in client.get("/login").text


def test_demo_destructive_actions_blocked(make_client):
    client = make_client()
    _demo_login(client)
    resp = client.post(
        "/settings/password",
        data={"current": "demo1234", "new": "hacked1", "confirm": "hacked1"},
        follow_redirects=False,
    )
    assert resp.headers["location"] == "/settings"
    with client.app.state.db.connect() as conn:
        assert conn.execute(
            "SELECT password_hash FROM users WHERE login = 'demo'"
        ).fetchone()["password_hash"]
    assert "Смена пароля" not in client.get("/settings").text
    assert "Стереть / Удалить аккаунт" not in client.get("/settings").text
    assert client.get("/settings/delete-account", follow_redirects=False).headers[
        "location"
    ] == "/settings"
    resp = client.post(
        "/settings/delete-account", data={"confirm": "удалить"}, follow_redirects=False
    )
    assert resp.headers["location"] == "/settings"
    erase = client.get("/settings/erase-all", follow_redirects=False)
    assert erase.headers["location"] == "/settings"
    resp = client.post("/settings/erase-all", follow_redirects=False)
    assert resp.headers["location"] == "/settings"
    with client.app.state.db.connect() as conn:
        users = conn.execute("SELECT COUNT(*) AS c FROM users").fetchone()["c"]
        balance = conn.execute("SELECT initial_balance FROM users WHERE login = 'demo'").fetchone()
    assert users == 1
    assert balance["initial_balance"] == 50000


def test_reset_demo_cli(make_client, monkeypatch, capsys):
    client = make_client()
    _demo_login(client)
    client.post("/payments", data={"day": "5", "amount": "9999", "name": "junk"})
    client.post("/add", data={"amount": "1000"})

    monkeypatch.setattr("sys.argv", ["manage.py", "reset-demo"])
    manage_main()
    out = capsys.readouterr().out
    assert "recreated" in out

    resp = client.post("/login", data={"username": "demo", "password": "demo1234"})
    assert resp.status_code == 200
    with client.app.state.db.connect() as conn:
        user = conn.execute("SELECT * FROM users WHERE login = 'demo'").fetchone()
        payments = conn.execute(
            "SELECT COUNT(*) AS c FROM fixed_payments WHERE user_id = ?", (user["id"],)
        ).fetchone()["c"]
        transactions = conn.execute(
            "SELECT COUNT(*) AS c FROM transactions WHERE user_id = ?", (user["id"],)
        ).fetchone()["c"]
    assert user["initial_balance"] == 50000
    assert payments == 13
    assert transactions > 0
    assert "Укажите стартовую сумму баланса" not in client.get("/").text


def test_demo_not_admin_even_if_role_changed(make_client):
    client = make_client()
    _demo_login(client)
    with client.app.state.db.connect() as conn:
        conn.execute("UPDATE users SET role = 'admin' WHERE login = 'demo'")
    client.post("/logout", follow_redirects=False)
    resp = client.post("/demo-login", follow_redirects=False)
    assert resp.status_code == 303
    with client.app.state.db.connect() as conn:
        role = conn.execute("SELECT role FROM users WHERE login = 'demo'").fetchone()["role"]
    assert role == "user"
