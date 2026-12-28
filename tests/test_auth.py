import sqlite3

from fastapi.testclient import TestClient

from app.manage import BACKUP_KEEP
from app.manage import main as manage_main


def login(client: TestClient, username: str = "owner", password: str = "secret1") -> None:
    resp = client.post("/login", data={"username": username, "password": password})
    assert resp.status_code == 200


def test_email_registration_creates_user(make_client, register_email):
    client = make_client()
    resp, confirmed, sent = register_email(client, "newuser")
    assert resp.status_code == 303
    assert resp.headers["location"] == "/register/confirm?email=newuser@example.com"
    assert sent["email"] == "newuser@example.com"
    assert sent["code"].isdigit() and len(sent["code"]) == 6
    assert confirmed.status_code == 303
    assert confirmed.headers["location"] == "/"
    with client.app.state.db.connect() as conn:
        user = conn.execute("SELECT * FROM users WHERE login = 'newuser'").fetchone()
        pending = conn.execute("SELECT COUNT(*) AS c FROM pending_registrations").fetchone()["c"]
    assert user["role"] == "user"
    assert user["email"] == "newuser@example.com"
    assert pending == 0
    assert client.get("/").status_code == 200


def test_no_auto_admin(make_client, register_email):
    client = make_client()
    register_email(client, "first")
    with client.app.state.db.connect() as conn:
        role = conn.execute("SELECT role FROM users WHERE login = 'first'").fetchone()["role"]
    assert role == "user"


def test_email_registration_bad_code(make_client, register_email):
    client = make_client()
    resp, _, sent = register_email(client, "newuser", confirm=False)
    for _ in range(5):
        bad = client.post(
            "/register/confirm", data={"email": sent["email"], "code": "000000"}
        )
    assert bad.status_code == 200
    assert "Неверный код" in bad.text
    final = client.post(
        "/register/confirm",
        data={"email": sent["email"], "code": sent["code"]},
        follow_redirects=False,
    )
    assert final.headers["location"] == "/register?err=too_many_attempts"
    with client.app.state.db.connect() as conn:
        users = conn.execute("SELECT COUNT(*) AS c FROM users").fetchone()["c"]
        pending = conn.execute("SELECT COUNT(*) AS c FROM pending_registrations").fetchone()["c"]
    assert users == 0
    assert pending == 0


def test_email_registration_expired_code(make_client, register_email):
    client = make_client()
    resp, _, sent = register_email(client, "newuser", confirm=False)
    with client.app.state.db.connect() as conn:
        conn.execute("UPDATE pending_registrations SET expires_at = '2020-01-01 00:00:00'")
    final = client.post(
        "/register/confirm",
        data={"email": sent["email"], "code": sent["code"]},
        follow_redirects=False,
    )
    assert final.headers["location"] == "/register?err=expired"


def test_email_registration_resend(make_client, register_email):
    client = make_client()
    resp, _, sent = register_email(client, "newuser", confirm=False)
    original_code = sent["code"]
    resent = client.post(
        "/register/resend", data={"email": sent["email"]}, follow_redirects=False
    )
    assert resent.status_code == 303
    assert "resent=1" in resent.headers["location"]
    assert sent["code"] != original_code
    with client.app.state.db.connect() as conn:
        code = conn.execute("SELECT code FROM pending_registrations").fetchone()["code"]
    assert code == sent["code"]
    confirmed = client.post(
        "/register/confirm",
        data={"email": sent["email"], "code": code},
        follow_redirects=False,
    )
    assert confirmed.headers["location"] == "/"


def test_email_registration_resend_limit(make_client, register_email):
    client = make_client()
    resp, _, sent = register_email(client, "newuser", confirm=False)
    for _ in range(2):
        ok = client.post(
            "/register/resend", data={"email": sent["email"]}, follow_redirects=False
        )
        assert ok.status_code == 303
    limited = client.post(
        "/register/resend", data={"email": sent["email"]}, follow_redirects=False
    )
    assert limited.status_code == 200
    assert "Слишком много отправок кода" in limited.text


def test_email_registration_duplicates(make_client, create_admin, register_email):
    client = make_client()
    create_admin(email="owner@example.com")
    resp, _, _ = register_email(client, "owner")
    assert "Такой логин уже занят" in resp.text
    resp, _, _ = register_email(client, "other", email="owner@example.com")
    assert "Этот email уже используется" in resp.text


def test_email_registration_send_failure(make_client, monkeypatch):
    client = make_client()
    from app.mailer import MailError

    monkeypatch.setattr(
        "app.mailer.send_code",
        lambda settings, email, code, lang: (_ for _ in ()).throw(MailError("down")),
    )
    resp = client.post(
        "/register",
        data={"username": "newuser", "password": "secret1", "email": "new@example.com"},
    )
    assert "Не удалось отправить письмо" in resp.text
    with client.app.state.db.connect() as conn:
        pending = conn.execute("SELECT COUNT(*) AS c FROM pending_registrations").fetchone()["c"]
    assert pending == 0


def test_rate_limit_per_ip(make_client, register_email):
    client = make_client()
    for i in range(10):
        resp, _, _ = register_email(client, f"user{i}", confirm=False)
        assert resp.status_code == 303
    resp, _, _ = register_email(client, "user10", confirm=False)
    assert "Слишком много регистраций с этого адреса" in resp.text


def test_invite_registration_direct(make_client, create_admin, register_email):
    client = make_client()
    create_admin()
    with client.app.state.db.connect() as conn:
        owner_id = conn.execute("SELECT id FROM users WHERE login = 'owner'").fetchone()["id"]
        conn.execute(
            "INSERT INTO invite_codes (code, created_by) VALUES ('ABCD1234', ?)", (owner_id,)
        )
    resp, confirmed, sent = register_email(client, "guest", invite="ABCD1234")
    assert resp.status_code == 303
    assert resp.headers["location"] == "/"
    assert sent == {}
    with client.app.state.db.connect() as conn:
        guest = conn.execute("SELECT * FROM users WHERE login = 'guest'").fetchone()
        invite = conn.execute("SELECT * FROM invite_codes WHERE code = 'ABCD1234'").fetchone()
    assert guest["role"] == "user"
    assert invite["used_by"] == guest["id"]
    assert invite["used_at"] is not None

    resp, _, _ = register_email(client, "again", invite="ABCD1234", confirm=False)
    assert "Инвайт-код неверный" in resp.text


def test_login_logout_flow(make_client, create_admin):
    client = make_client()
    create_admin()
    resp = client.post("/login", data={"username": "owner", "password": "wrong"})
    assert resp.status_code == 200
    assert "Неверный логин или пароль" in resp.text

    resp = client.post(
        "/login", data={"username": "owner", "password": "secret1"}, follow_redirects=False
    )
    assert resp.status_code == 303
    assert client.cookies["session"]
    assert client.get("/").status_code == 200

    client.post("/logout", follow_redirects=False)
    with client.app.state.db.connect() as conn:
        sessions_left = conn.execute("SELECT COUNT(*) AS c FROM sessions").fetchone()["c"]
    assert sessions_left == 0
    anon = client.get("/", follow_redirects=False)
    assert anon.status_code == 303


def test_login_redirects_authed_user(make_client, create_admin):
    client = make_client()
    create_admin()
    login(client)
    resp = client.get("/login", follow_redirects=False)
    assert resp.status_code == 303
    assert resp.headers["location"] == "/"


def test_session_survives_restart(make_client, create_admin):
    client = make_client()
    create_admin()
    login(client)
    token = client.cookies["session"]

    fresh = make_client()
    fresh.cookies.set("session", token)
    assert fresh.get("/").status_code == 200


def test_validation_errors(make_client):
    client = make_client()
    resp = client.post("/register", data={"username": "a", "password": "secret1"})
    assert "Логин: 3–40 символов" in resp.text
    resp = client.post("/register", data={"username": "valid_login", "password": "123"})
    assert "не короче 6 символов" in resp.text
    resp = client.post(
        "/register", data={"username": "valid_login", "password": "secret1", "email": "nope"}
    )
    assert "Введите корректный email" in resp.text


def test_cli_invite_reset_and_admin(make_client, create_admin, monkeypatch, capsys):
    client = make_client()
    create_admin()

    monkeypatch.setattr("sys.argv", ["manage.py", "create-invite"])
    manage_main()
    assert "invite code:" in capsys.readouterr().out

    monkeypatch.setattr("sys.argv", ["manage.py", "list-users"])
    manage_main()
    assert "owner" in capsys.readouterr().out

    monkeypatch.setattr(
        "sys.argv", ["manage.py", "reset-password", "owner", "--password", "newpass1"]
    )
    manage_main()

    client.post("/logout", follow_redirects=False)
    with client.app.state.db.connect() as conn:
        sessions_left = conn.execute("SELECT COUNT(*) AS c FROM sessions").fetchone()["c"]
    assert sessions_left == 0

    resp = client.post(
        "/login", data={"username": "owner", "password": "newpass1"}, follow_redirects=False
    )
    assert resp.status_code == 303


def test_cli_backup(make_client, create_admin, tmp_env, monkeypatch, capsys):
    client = make_client()
    create_admin()

    monkeypatch.setattr("sys.argv", ["manage.py", "backup"])
    manage_main()
    assert "backup written" in capsys.readouterr().out

    backups = sorted((tmp_env / "backups").glob("app-*.db"))
    assert len(backups) == 1
    conn = sqlite3.connect(backups[0])
    try:
        users = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    finally:
        conn.close()
    assert users == 1

    for _ in range(BACKUP_KEEP):
        manage_main()
    backups = sorted((tmp_env / "backups").glob("app-*.db"))
    assert len(backups) == BACKUP_KEEP

    resp = client.post("/login", data={"username": "owner", "password": "newpass1"})
    assert resp.status_code == 200
