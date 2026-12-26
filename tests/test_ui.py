def test_login_shows_full_brand(make_client):
    page = make_client().get("/login").text
    assert "Money Mentor" in page
    assert "brand-logo" not in page


def test_header_shows_mm_logo(auth_client):
    page = auth_client.get("/").text
    assert 'class="brand-logo">M<span>M</span>' in page
    assert 'class="brand-name"' not in page


def test_header_user_menu_holds_lang_and_logout(auth_client):
    page = auth_client.get("/").text
    assert "data-user-menu" in page
    assert page.index('class="help-link"') < page.index("data-user-menu")
    panel = page.split("user-menu-panel", 1)[1].split("</details>", 1)[0]
    assert 'action="/logout"' in panel
    assert 'class="logout-btn"' in panel
    assert 'href="/lang/ru"' in panel
    assert 'href="/lang/en"' in panel


def test_logout_not_in_plain_header_for_guest(make_client):
    page = make_client().get("/login").text
    assert 'action="/logout"' not in page
    assert "data-user-menu" not in page


def test_nav_uses_balance_label(auth_client):
    page = auth_client.get("/").text
    assert ">Баланс</a>" in page


def test_index_has_no_balance_caption(auth_client):
    page = auth_client.get("/").text
    assert "Остаток на счете" not in page
    assert "balance-label" not in page


def test_inner_pages_have_back_icon(auth_client):
    for path in (
        "/add",
        "/history",
        "/payments",
        "/auto-income",
        "/settings/profile",
        "/settings/password",
    ):
        page = auth_client.get(path).text
        assert "back-link" in page or "close-link" in page, path
        assert "home-link" not in page, path


def test_first_level_pages_have_no_home(auth_client):
    for path in ("/forecast", "/settings", "/help"):
        page = auth_client.get(path).text
        assert "home-link" not in page, path
        assert "back-link" not in page, path


def test_calculator_has_close_button(auth_client):
    page = auth_client.get("/add").text
    assert 'href="/" class="close-link"' in page
    assert 'name="source_id"' in page
    assert "необязательно" not in page
    assert "source-add" in page
    assert "(+)" not in page


def test_history_has_back_to_forecast(auth_client):
    page = auth_client.get("/history").text
    assert 'href="/forecast" class="back-link"' in page


def test_pages_not_cacheable(make_client, auth_client):
    for path in ("/login", "/register"):
        assert "no-store" in make_client().get(path).headers["cache-control"]
    for path in ("/", "/forecast", "/settings", "/help"):
        assert "no-store" in auth_client.get(path).headers["cache-control"]
    static_cache = auth_client.get("/static/css/app.css").headers.get("cache-control", "")
    assert "no-store" not in static_cache


def test_logout_clears_site_cache(make_client):
    client = make_client()
    resp = client.post(
        "/register", data={"username": "owner", "password": "secret1"}, follow_redirects=False
    )
    assert resp.status_code == 303
    resp = client.post("/logout", follow_redirects=False)
    assert resp.headers["clear-site-data"] == '"cache"'
