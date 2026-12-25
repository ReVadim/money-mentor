import sqlite3

from fastapi.testclient import TestClient

from app.manage import BACKUP_KEEP
from app.manage import main as manage_main


def register_first(client: TestClient, login: str = "owner", password: str = "secret1") -> None:
    resp = client.post(
        "/register",
        data={"username": login, "password": password},
        follow_redirects=False,
    )
    assert resp.status_code == 303
    assert resp.headers["location"] == "/"


def test_first_user_becomes_admin(make_client):
    client = make_client()
    register_first(client)
    resp = client.get("/")
    assert resp.status_code == 200
    assert "owner" in resp.text
    db = client.app.state.db
    with db.connect() as conn:
        user = conn.execute("SELECT * FROM users").fetchone()
    assert user["role"] == "admin"


def test_second_user_requires_invite(make_client):
    client = make_client()
    register_first(client)
    client.post("/logout", follow_redirects=False)

    resp = client.post(
        "/register",
        data={"username": "guest", "password": "secret1", "invite": ""},
    )
    assert resp.status_code == 200
    assert "Инвайт-код неверный" in resp.text

    db = client.app.state.db
    with db.connect() as conn:
        admin_id = conn.execute("SELECT id FROM users WHERE login = 'owner'").fetchone()["id"]
        conn.execute(
            "INSERT INTO invite_codes (code, created_by) VALUES ('ABCD1234', ?)", (admin_id,)
        )

    resp = client.post(
        "/register",
        data={"username": "guest", "password": "secret1", "invite": "ABCD1234"},
        follow_redirects=False,
    )
    assert resp.status_code == 303
    with db.connect() as conn:
        guest = conn.execute("SELECT * FROM users WHERE login = 'guest'").fetchone()
        invite = conn.execute("SELECT * FROM invite_codes WHERE code = 'ABCD1234'").fetchone()
    assert guest["role"] == "user"
    assert invite["used_by"] == guest["id"]
    assert invite["used_at"] is not None

    client.post("/logout", follow_redirects=False)
    resp = client.post(
        "/register",
        data={"username": "again", "password": "secret1", "invite": "ABCD1234"},
    )
    assert resp.status_code == 200
    assert "Инвайт-код неверный" in resp.text


def test_login_logout_flow(make_client):
    client = make_client()
    register_first(client)
    client.post("/logout", follow_redirects=False)

    with client.app.state.db.connect() as conn:
        sessions_left = conn.execute("SELECT COUNT(*) AS c FROM sessions").fetchone()["c"]
    assert sessions_left == 0

    anon = client.get("/", follow_redirects=False)
    assert anon.status_code == 303

    resp = client.post("/login", data={"username": "owner", "password": "wrong"})
    assert resp.status_code == 200
    assert "Неверный логин или пароль" in resp.text

    resp = client.post(
        "/login",
        data={"username": "owner", "password": "secret1"},
        follow_redirects=False,
    )
    assert resp.status_code == 303
    assert client.cookies["session"]
    assert client.get("/").status_code == 200


def test_login_redirects_authed_user(make_client):
    client = make_client()
    register_first(client)
    resp = client.get("/login", follow_redirects=False)
    assert resp.status_code == 303
    assert resp.headers["location"] == "/"


def test_session_survives_restart(make_client, tmp_env):
    client = make_client()
    register_first(client)
    token = client.cookies["session"]

    fresh = make_client()
    fresh.cookies.set("session", token)
    assert fresh.get("/").status_code == 200


def test_validation_errors(make_client):
    client = make_client()
    resp = client.post(
        "/register",
        data={"username": "a", "password": "secret1"},
    )
    assert "Логин: 3–40 символов" in resp.text
    resp = client.post(
        "/register",
        data={"username": "valid_login", "password": "123"},
    )
    assert "не короче 6 символов" in resp.text


def test_cli_invite_and_reset(make_client, tmp_env, monkeypatch, capsys):
    client = make_client()
    register_first(client)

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


def test_cli_backup(make_client, tmp_env, monkeypatch, capsys):
    client = make_client()
    register_first(client)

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
