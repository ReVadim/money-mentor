import calendar as pycalendar

from app.clock import local_today
from app.routers.templates import EN_MONTHS_FULL, RU_MONTHS_FULL


def test_calendar_requires_auth(make_client):
    resp = make_client().get("/calendar", follow_redirects=False)
    assert resp.status_code == 303
    assert resp.headers["location"] == "/login"


def test_calendar_page_renders_current_month(auth_client):
    today = local_today("Europe/Moscow")
    page = auth_client.get("/calendar").text
    assert f"{RU_MONTHS_FULL[today.month - 1]} {today.year}" in page
    assert ">пн<" in page and ">вс<" in page
    assert page.count('class="cal-day') >= pycalendar.monthrange(today.year, today.month)[1]
    assert f'class="cal-day cal-today">{today.day}</span>' in page
    assert 'href="/" class="close-link"' in page


def test_calendar_page_english(auth_client):
    auth_client.post(
        "/settings/profile",
        data={"forecast_weeks": "2", "language": "en", "timezone": "Europe/Moscow"},
    )
    today = local_today("Europe/Moscow")
    page = auth_client.get("/calendar").text
    assert f"{EN_MONTHS_FULL[today.month - 1]} {today.year}" in page
    assert ">Mon<" in page and ">Sun<" in page
    assert ">пн<" not in page
