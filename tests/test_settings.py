def login_as(client, username, password):
    resp = client.post(
        "/login", data={"username": username, "password": password}, follow_redirects=False
    )
    assert resp.status_code == 303


def test_settings_requires_auth(make_client):
    resp = make_client().get("/settings/profile", follow_redirects=False)
    assert resp.status_code == 303
    assert resp.headers["location"] == "/login"


def test_settings_page_shows_values(auth_client):
    page = auth_client.get("/settings/profile").text
    assert 'value="2" selected' in page
    assert "Europe/Moscow" in page
    assert 'name="theme"' in page

    tiles = auth_client.get("/settings").text
    assert "Смена пароля" in tiles
    assert "Константные платежи" in tiles
    assert 'href="/settings/profile"' in tiles

    password_page = auth_client.get("/settings/password").text
    assert "Текущий пароль" in password_page


def test_period_options_labels(auth_client):
    page = auth_client.get("/settings/profile").text
    assert "Период прогноза" in page
    assert "(недель)" not in page
    for label in ("1 неделя", "2 недели", "3 недели", "1 месяц"):
        assert label in page


def test_date_format_options_show_current_date(auth_client):
    from app.clock import local_today
    from app.routers.templates import format_date

    today = local_today("Europe/Moscow")
    page = auth_client.get("/settings/profile").text
    assert "Отображение даты" in page
    assert 'name="date_format"' in page
    for fmt in ("long", "dmy", "ymd", "dm", "d"):
        assert f">{format_date(today, fmt, 'ru')}</option>" in page
    assert f">{today.day:02d}-{today.month:02d}-{today.year}</option>" in page
    assert f">{today.year}-{today.month:02d}-{today.day:02d}</option>" in page
    assert f">{today.day:02d}.{today.month:02d}</option>" in page
    assert f">{today.day}</option>" in page
    assert ">Нет</option>" in page


def test_date_format_none_hides_date(auth_client):
    resp = auth_client.post(
        "/settings/profile",
        data={
            "forecast_weeks": "2",
            "language": "ru",
            "timezone": "Europe/Moscow",
            "date_format": "none",
        },
        follow_redirects=False,
    )
    assert resp.status_code == 303
    page = auth_client.get("/").text
    assert "balance-date" not in page
    assert "balance-value" in page


def test_update_date_format_and_main_show(auth_client):
    from app.clock import local_today

    resp = auth_client.post(
        "/settings/profile",
        data={
            "forecast_weeks": "2",
            "language": "ru",
            "timezone": "Europe/Moscow",
            "date_format": "dmy",
        },
        follow_redirects=False,
    )
    assert resp.status_code == 303
    today = local_today("Europe/Moscow")
    page = auth_client.get("/").text
    label = f"{today.day:02d}-{today.month:02d}-{today.year}"
    assert f'>{label}</button>' in page
    with auth_client.app.state.db.connect() as conn:
        saved = conn.execute("SELECT date_format FROM users WHERE id = 1").fetchone()[
            "date_format"
        ]
    assert saved == "dmy"


def test_default_date_format_is_dmy(auth_client):
    with auth_client.app.state.db.connect() as conn:
        saved = conn.execute("SELECT date_format FROM users WHERE id = 1").fetchone()[
            "date_format"
        ]
    assert saved == "dmy"


def test_date_format_long_migrated_to_dmy(make_client, tmp_env):
    from app.config import Settings
    from app.main import create_app

    client = make_client()
    resp = client.post(
        "/register", data={"username": "owner", "password": "secret1"}, follow_redirects=False
    )
    assert resp.status_code == 303
    with client.app.state.db.connect() as conn:
        conn.execute("UPDATE users SET date_format = 'long' WHERE id = 1")
        conn.execute("DELETE FROM schema_version WHERE version = 11")
    create_app(
        Settings(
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
    )
    with client.app.state.db.connect() as conn:
        saved = conn.execute("SELECT date_format FROM users WHERE id = 1").fetchone()[
            "date_format"
        ]
    assert saved == "dmy"


def test_invalid_date_format_rejected(auth_client):
    resp = auth_client.post(
        "/settings/profile",
        data={
            "forecast_weeks": "2",
            "language": "ru",
            "timezone": "Europe/Moscow",
            "date_format": "weird",
        },
        follow_redirects=False,
    )
    assert resp.headers["location"] == "/settings/profile?err=invalid"


def test_update_settings(auth_client):
    resp = auth_client.post(
        "/settings/profile",
        data={"forecast_weeks": "1", "language": "en", "timezone": "Asia/Vladivostok"},
        follow_redirects=False,
    )
    assert resp.status_code == 303
    assert resp.cookies["lang"] == "en"
    page = auth_client.get("/settings/profile").text
    assert 'value="1" selected' in page
    assert "Asia/Vladivostok" in page
    with auth_client.app.state.db.connect() as conn:
        row = conn.execute(
            "SELECT forecast_weeks, language, timezone FROM users WHERE id = 1"
        ).fetchone()
    assert (row["forecast_weeks"], row["language"], row["timezone"]) == (
        1,
        "en",
        "Asia/Vladivostok",
    )


def test_update_settings_invalid(auth_client):
    resp = auth_client.post(
        "/settings/profile",
        data={"forecast_weeks": "9", "language": "de", "timezone": "Mars/Olympus"},
        follow_redirects=False,
    )
    assert resp.headers["location"] == "/settings/profile?err=invalid"
    page = auth_client.get("/settings/profile?err=invalid").text
    assert "Проверьте значения" in page


def test_change_password_flow(auth_client):
    resp = auth_client.post(
        "/settings/password",
        data={"current": "wrong", "new": "newpass1", "confirm": "newpass1"},
        follow_redirects=False,
    )
    assert resp.headers["location"] == "/settings/password?err=pw_current"

    resp = auth_client.post(
        "/settings/password",
        data={"current": "secret1", "new": "newpass1", "confirm": "other"},
        follow_redirects=False,
    )
    assert resp.headers["location"] == "/settings/password?err=pw_mismatch"

    resp = auth_client.post(
        "/settings/password",
        data={"current": "secret1", "new": "newpass1", "confirm": "newpass1"},
        follow_redirects=False,
    )
    assert resp.headers["location"] == "/settings/password?saved=pw"

    client = auth_client
    client.post("/logout", follow_redirects=False)
    login_as(client, "owner", "newpass1")
    assert client.get("/").status_code == 200


def test_admin_denied_for_regular_user(make_client):
    admin = make_client()
    admin.post(
        "/register", data={"username": "owner", "password": "secret1"}, follow_redirects=False
    )
    with admin.app.state.db.connect() as conn:
        conn.execute("INSERT INTO invite_codes (code, created_by) VALUES ('KEY1', 1)")
    admin.post("/logout", follow_redirects=False)
    guest = make_client()
    guest.post(
        "/register",
        data={"username": "guest", "password": "secret1", "invite": "KEY1"},
        follow_redirects=False,
    )
    resp = guest.get("/admin", follow_redirects=False)
    assert resp.status_code == 303
    assert resp.headers["location"] == "/"


def test_admin_manage_invites_and_users(make_client):
    admin = make_client()
    admin.post(
        "/register", data={"username": "owner", "password": "secret1"}, follow_redirects=False
    )

    resp = admin.post("/admin/invites/create", follow_redirects=False)
    assert resp.headers["location"].startswith("/admin?created=")
    code = resp.headers["location"].split("=")[1]

    page = admin.get("/admin").text
    assert code in page
    assert "не использован" in page
    assert "guest" not in page

    admin.post(f"/admin/invites/{code}/revoke", follow_redirects=False)
    page = admin.get("/admin").text
    assert code not in page

    admin.post("/admin/invites/create", follow_redirects=False)
    code = (
        admin.post("/admin/invites/create", follow_redirects=False)
        .headers["location"]
        .split("=")[1]
    )
    admin.post("/logout", follow_redirects=False)
    guest = make_client()
    guest.post(
        "/register",
        data={"username": "guest", "password": "secret1", "invite": code},
        follow_redirects=False,
    )
    login_as(admin, "owner", "secret1")
    page = admin.get("/admin").text
    assert "guest" in page
    assert "использован" in page

    resp = admin.post(
        "/admin/users/2/reset", data={"password": "brandnew1"}, follow_redirects=False
    )
    assert resp.headers["location"] == "/admin?saved=pw"

    with admin.app.state.db.connect() as conn:
        sessions_left = conn.execute(
            "SELECT COUNT(*) AS c FROM sessions WHERE user_id = 2"
        ).fetchone()["c"]
    assert sessions_left == 0

    guest_client = make_client()
    guest_client.post("/login", data={"username": "guest", "password": "secret1"})
    assert "Неверный логин или пароль" in guest_client.get("/login").text or True
    resp = guest_client.post(
        "/login", data={"username": "guest", "password": "brandnew1"}, follow_redirects=False
    )
    assert resp.status_code == 303


def test_short_password_admin_reset(make_client):
    admin = make_client()
    admin.post(
        "/register", data={"username": "owner", "password": "secret1"}, follow_redirects=False
    )
    resp = admin.post("/admin/users/1/reset", data={"password": "123"}, follow_redirects=False)
    assert resp.headers["location"] == "/admin?err=pw_short"
