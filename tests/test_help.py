def test_help_requires_auth(make_client):
    resp = make_client().get("/help", follow_redirects=False)
    assert resp.status_code == 303
    assert resp.headers["location"] == "/login"


def test_help_page_russian(auth_client):
    page = auth_client.get("/help").text
    assert "Справка" in page
    assert "С чего начать" in page
    assert "Как работает прогноз" in page
    assert "Частые вопросы" in page
    assert "00:01" in page


def test_help_page_english(auth_client):
    auth_client.post(
        "/settings/profile",
        data={"forecast_weeks": "2", "language": "en", "timezone": "Europe/Moscow"},
    )
    page = auth_client.get("/help").text
    assert "Getting started" in page
    assert "How the forecast works" in page
    assert "FAQ" in page


def test_help_link_in_nav(auth_client):
    page = auth_client.get("/").text
    assert 'href="/help"' in page
