def test_sw_js_served_at_root(make_client):
    resp = make_client().get("/sw.js")
    assert resp.status_code == 200
    assert "javascript" in resp.headers["content-type"]
    assert "Service-Worker-Allowed" in resp.headers
    assert "const CACHE = \"mm-cache-v" in resp.text
    assert "/offline" in resp.text


def test_offline_page_russian(make_client):
    page = make_client().get("/offline").text
    assert "Нет соединения" in page
    assert "Повторить" in page


def test_offline_page_english(make_client):
    client = make_client()
    client.cookies.set("lang", "en")
    page = client.get("/offline").text
    assert "You are offline" in page
    assert "Retry" in page


def test_install_button_present(auth_client):
    page = auth_client.get("/").text
    assert 'id="install-btn"' in page


def test_nav_active_balance(auth_client):
    page = auth_client.get("/").text
    assert '<a href="/" class="active">' in page
    assert '<a href="/forecast" class="">' in page


def test_nav_active_forecast(auth_client):
    page = auth_client.get("/forecast").text
    assert '<a href="/forecast" class="active">' in page
    assert '<a href="/" class="">' in page


def test_nav_active_settings(auth_client):
    page = auth_client.get("/settings").text
    assert '<a href="/settings" class="active">' in page


def test_manifest_icons(make_client):
    manifest = make_client().get("/static/manifest.webmanifest").text
    assert "icon-192.png" in manifest
    assert "icon-512.png" in manifest
    assert "maskable" in manifest


def test_icon_files_exist(make_client):
    client = make_client()
    for path in (
        "/static/icons/icon-192.png",
        "/static/icons/icon-512.png",
        "/static/icons/apple-touch-icon.png",
        "/static/icons/favicon-64.png",
        "/static/icons/icon.svg",
    ):
        assert client.get(path).status_code == 200, path


def test_head_links_favicon(auth_client):
    page = auth_client.get("/").text
    assert 'href="/static/icons/favicon-64.png"' in page
    assert 'href="/static/icons/apple-touch-icon.png"' in page
