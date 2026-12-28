from datetime import time

from app.themes import resolve_theme, valid_time


def test_fixed_themes():
    assert resolve_theme("dark", "07:00", "21:30", time(12, 0)) == "dark"
    assert resolve_theme("light", "07:00", "21:30", time(23, 0)) == "light"


def test_auto_day_window():
    assert resolve_theme("auto", "07:00", "21:30", time(7, 0)) == "light"
    assert resolve_theme("auto", "07:00", "21:30", time(12, 0)) == "light"
    assert resolve_theme("auto", "07:00", "21:30", time(21, 29)) == "light"
    assert resolve_theme("auto", "07:00", "21:30", time(21, 30)) == "dark"
    assert resolve_theme("auto", "07:00", "21:30", time(6, 59)) == "dark"


def test_auto_window_crosses_midnight():
    assert resolve_theme("auto", "21:00", "06:00", time(22, 0)) == "light"
    assert resolve_theme("auto", "21:00", "06:00", time(5, 59)) == "light"
    assert resolve_theme("auto", "21:00", "06:00", time(6, 0)) == "dark"
    assert resolve_theme("auto", "21:00", "06:00", time(12, 0)) == "dark"


def test_auto_equal_times_is_dark():
    assert resolve_theme("auto", "08:00", "08:00", time(12, 0)) == "dark"


def test_unknown_theme_is_light():
    assert resolve_theme(None, "07:00", "21:30", time(12, 0)) == "light"
    assert resolve_theme("neon", "07:00", "21:30", time(12, 0)) == "light"


def test_valid_time():
    assert valid_time("07:00")
    assert valid_time("21:30")
    assert valid_time("00:00")
    assert not valid_time("24:00")
    assert not valid_time("7:00")
    assert not valid_time("")
    assert not valid_time(None)


def test_settings_page_has_theme_fields(auth_client):
    page = auth_client.get("/settings/profile").text
    assert 'name="theme"' in page
    assert 'name="theme_day_from"' in page
    assert 'name="theme_day_to"' in page
    assert 'value="light" selected' in page
    assert ">Авто<" in page
    assert "data-theme-times" in page
    assert "data-theme-times hidden" in page


def test_theme_times_visible_for_auto(auth_client):
    auth_client.post(
        "/settings/profile",
        data={
            "forecast_weeks": "2",
            "language": "ru",
            "timezone": "Europe/Moscow",
            "theme": "auto",
            "theme_day_from": "07:00",
            "theme_day_to": "21:30",
        },
        follow_redirects=False,
    )
    page = auth_client.get("/settings/profile").text
    assert "data-theme-times" in page
    assert "data-theme-times hidden" not in page


def test_theme_window_to_before_from_rejected(auth_client):
    resp = auth_client.post(
        "/settings/profile",
        data={
            "forecast_weeks": "2",
            "language": "ru",
            "timezone": "Europe/Moscow",
            "theme": "auto",
            "theme_day_from": "21:30",
            "theme_day_to": "06:30",
        },
        follow_redirects=False,
    )
    assert resp.headers["location"] == "/settings/profile?err=invalid"


def test_save_light_theme(auth_client):
    resp = auth_client.post(
        "/settings/profile",
        data={
            "forecast_weeks": "2",
            "language": "ru",
            "timezone": "Europe/Moscow",
            "theme": "light",
            "theme_day_from": "08:00",
            "theme_day_to": "20:00",
        },
        follow_redirects=False,
    )
    assert resp.status_code == 303
    page = auth_client.get("/").text
    assert 'data-theme="light"' in page
    assert 'data-theme-mode="light"' in page


def test_save_auto_theme(auth_client):
    auth_client.post(
        "/settings/profile",
        data={
            "forecast_weeks": "2",
            "language": "ru",
            "timezone": "Europe/Moscow",
            "theme": "auto",
            "theme_day_from": "06:00",
            "theme_day_to": "23:00",
        },
        follow_redirects=False,
    )
    page = auth_client.get("/").text
    assert 'data-theme-mode="auto"' in page
    assert 'data-day-from="06:00"' in page
    assert 'data-day-to="23:00"' in page


def test_invalid_time_rejected(auth_client):
    resp = auth_client.post(
        "/settings/profile",
        data={
            "forecast_weeks": "2",
            "language": "ru",
            "timezone": "Europe/Moscow",
            "theme": "auto",
            "theme_day_from": "25:99",
            "theme_day_to": "20:00",
        },
        follow_redirects=False,
    )
    assert resp.headers["location"] == "/settings/profile?err=invalid"


def test_invalid_theme_value_rejected(auth_client):
    resp = auth_client.post(
        "/settings/profile",
        data={
            "forecast_weeks": "2",
            "language": "ru",
            "timezone": "Europe/Moscow",
            "theme": "neon",
            "theme_day_from": "07:00",
            "theme_day_to": "21:30",
        },
        follow_redirects=False,
    )
    assert resp.headers["location"] == "/settings/profile?err=invalid"


def test_auth_page_is_light(make_client):
    page = make_client().get("/login").text
    assert 'data-theme="light"' in page
    assert 'data-theme-mode="light"' in page


def test_offline_page_is_light(make_client):
    page = make_client().get("/offline").text
    assert 'data-theme="light"' in page


def test_new_user_theme_defaults_to_light(auth_client):
    page = auth_client.get("/").text
    assert 'data-theme="light"' in page
    assert 'data-theme-mode="light"' in page
    with auth_client.app.state.db.connect() as conn:
        theme = conn.execute("SELECT theme FROM users WHERE id = 1").fetchone()["theme"]
    assert theme == "light"


def test_dark_theme_migrated_to_light(make_client, tmp_env):
    from app.config import Settings
    from app.main import create_app

    client = make_client()
    with client.app.state.db.connect() as conn:
        conn.execute(
            "INSERT INTO users (login, password_hash, role, language, timezone, theme) "
            "VALUES ('old', 'x', 'admin', 'ru', 'Europe/Moscow', 'dark')"
        )
        conn.execute("DELETE FROM schema_version WHERE version = 9")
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
            smtp_host="smtp.test",
            smtp_port=465,
            smtp_user="test@example.com",
            smtp_password="secret",
            smtp_from="from@example.com",
            demo_login="demo",
            demo_password="demo1234",
        )
    )
    with client.app.state.db.connect() as conn:
        theme = conn.execute("SELECT theme FROM users WHERE login = 'old'").fetchone()["theme"]
    assert theme == "light"
