def test_login_shows_full_brand(make_client):
    page = make_client().get("/login").text
    assert "Money Mentor" in page
    assert "brand-logo" not in page


def test_header_shows_mm_logo(auth_client):
    page = auth_client.get("/").text
    assert 'class="brand-logo">M<span>M</span>' in page
    assert 'class="brand-name"' not in page


def test_nav_uses_balance_label(auth_client):
    page = auth_client.get("/").text
    assert ">Баланс</a>" in page


def test_index_has_no_balance_caption(auth_client):
    page = auth_client.get("/").text
    assert "Остаток на счете" not in page
    assert "balance-label" not in page


def test_inner_pages_have_home_icon(auth_client):
    for path in ("/add", "/forecast", "/payments", "/help", "/settings"):
        page = auth_client.get(path).text
        assert "home-link" in page, path
        assert "←" not in page, path


def test_home_icon_absent_on_index(auth_client):
    page = auth_client.get("/").text
    assert "home-link" not in page
