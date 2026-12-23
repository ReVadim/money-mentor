import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


@pytest.fixture
def tmp_env(tmp_path, monkeypatch):
    monkeypatch.setenv("APP_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("APP_DB_NAME", "test.db")
    monkeypatch.setenv("APP_SECRET_KEY", "test-secret")
    return tmp_path


@pytest.fixture
def make_client(tmp_env):
    def _make() -> TestClient:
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
        )
        return TestClient(create_app(settings))

    return _make


@pytest.fixture
def auth_client(make_client):
    client = make_client()
    resp = client.post(
        "/register", data={"username": "owner", "password": "secret1"}, follow_redirects=False
    )
    assert resp.status_code == 303
    return client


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
