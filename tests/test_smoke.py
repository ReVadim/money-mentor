from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


def make_client(tmp_path) -> TestClient:
    settings = Settings(
        host="testserver",
        port=80,
        timezone="Europe/Moscow",
        data_dir=tmp_path,
        db_path=tmp_path / "test.db",
        secret_key="test-secret",
        default_lang="ru",
    )
    return TestClient(create_app(settings))


def test_healthz(tmp_path):
    resp = make_client(tmp_path).get("/healthz")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


def test_index_default_lang(tmp_path):
    resp = make_client(tmp_path).get("/")
    assert resp.status_code == 200
    assert "Money Mentor" in resp.text
    assert 'lang="ru"' in resp.text


def test_index_lang_query_sets_cookie(tmp_path):
    client = make_client(tmp_path)
    resp = client.get("/?lang=en")
    assert resp.status_code == 200
    assert 'lang="en"' in resp.text
    assert resp.cookies["lang"] == "en"


def test_lang_switch_redirect(tmp_path):
    client = make_client(tmp_path)
    resp = client.get("/lang/en", follow_redirects=False)
    assert resp.status_code == 303
    assert resp.headers["location"].startswith("/?lang=en")


def test_db_schema_applied(tmp_path):
    client = make_client(tmp_path)
    db = client.app.state.db
    with db.connect() as conn:
        versions = [row["version"] for row in conn.execute("SELECT version FROM schema_version")]
    assert versions == [1]
