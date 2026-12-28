def test_healthz(make_client):
    resp = make_client().get("/healthz")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


def test_anon_index_redirects_to_login(make_client):
    resp = make_client().get("/", follow_redirects=False)
    assert resp.status_code == 303
    assert resp.headers["location"] == "/login"


def test_lang_switch_redirect(make_client):
    resp = make_client().get("/lang/en", follow_redirects=False)
    assert resp.status_code == 303
    assert resp.headers["location"] == "/?lang=en"


def test_all_migrations_applied(make_client):
    client = make_client()
    db = client.app.state.db
    with db.connect() as conn:
        versions = [row["version"] for row in conn.execute("SELECT version FROM schema_version")]
    assert versions == [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13]
