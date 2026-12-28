import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.manage import main as manage_main


@pytest.fixture
def tmp_env(tmp_path, monkeypatch):
    monkeypatch.setenv("APP_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("APP_DB_NAME", "test.db")
    monkeypatch.setenv("APP_SECRET_KEY", "test-secret")
    return tmp_path


def _settings(tmp_env):
    return Settings(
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
        demo_login="demo",
        demo_password="demo1234",
    )


@pytest.fixture
def make_client(tmp_env):
    def _make() -> TestClient:
        return TestClient(create_app(_settings(tmp_env)))

    return _make


@pytest.fixture
def create_admin(tmp_env, monkeypatch):
    def _create(login: str = "owner", password: str = "secret1", email: str | None = None):
        argv = ["manage.py", "create-admin", login, "--password", password]
        if email:
            argv += ["--email", email]
        monkeypatch.setattr("sys.argv", argv)
        manage_main()

    return _create


@pytest.fixture
def auth_client(make_client, create_admin):
    client = make_client()
    create_admin()
    client.post(
        "/login", data={"username": "owner", "password": "secret1"}, follow_redirects=False
    )
    return client


@pytest.fixture
def register_email(monkeypatch):
    def _register(client, username, password="secret1", email=None, invite=None, confirm=True):
        email = email or f"{username}@example.com"
        sent = {}
        monkeypatch.setattr(
            "app.mailer.send_code",
            lambda settings, addr, code, lang: sent.update(email=addr, code=code, lang=lang),
        )
        data = {"username": username, "password": password, "email": email}
        if invite is not None:
            data["invite"] = invite
        resp = client.post("/register", data=data, follow_redirects=False)
        confirmed = None
        if confirm and resp.headers.get("location", "").startswith("/register/confirm"):
            confirmed = client.post(
                "/register/confirm",
                data={"email": email, "code": sent["code"]},
                follow_redirects=False,
            )
        return resp, confirmed, sent

    return _register


@pytest.fixture
def add_payment():
    def _add(client, day, amount, name=""):
        resp = client.post(
            "/payments",
            data={"day": str(day), "amount": str(amount), "name": name},
            follow_redirects=False,
        )
        assert resp.status_code == 303

    return _add
