import re
from datetime import date, timedelta

from app.clock import local_today
from app.ledger import add_transaction, balance
from app.routers.templates import RU_MONTHS, RU_MONTHS_FULL, format_date
from app.schedule import effective_date

LINE_RE = re.compile(
    r'<p class="debit-line"[^>]*><span class="debit-date">([^<]+)</span>'
    r'<span class="debit-sum">- ([^<]+)</span></p>'
)


def debit_lines(page):
    return LINE_RE.findall(page)


def test_format_date_variants():
    day = date(2026, 12, 26)
    assert format_date(day, "long", "ru") == "26 дек. 2026"
    assert format_date(day, "long", "en") == "26 Dec 2026"
    assert format_date(day, "dmy", "ru") == "26-12-2026"
    assert format_date(day, "ymd", "ru") == "2026-12-26"
    assert format_date(day, "dm", "ru") == "26.12"
    assert format_date(day, "d", "ru") == "26"
    assert format_date(day, "none", "ru") == ""


def test_main_shows_current_date_in_left_column(auth_client):
    today = local_today("Europe/Moscow")
    page = auth_client.get("/").text
    expected = format_date(today, "dmy", "ru")
    assert f'>{expected}</button>' in page
    assert 'data-calendar-toggle' in page
    assert '<div class="balance-divider"></div>' in page
    assert page.index("balance-date-wrap") < page.index("balance-value")
    assert '<link rel="stylesheet" href="/static/css/app.css?v=12">' in page
    assert '<script src="/static/js/app.js?v=12" defer></script>' in page
    assert "/calendar" not in page
    assert 'type="date"' not in page
    assert "data-date-picker" not in page


def test_main_calendar_dropdown_markup(auth_client):
    today = local_today("Europe/Moscow")
    page = auth_client.get("/").text
    assert 'class="calendar-pop" data-calendar-pop hidden' in page
    title = f'<span class="cal-title" data-calendar-title>{RU_MONTHS_FULL[today.month - 1]} '
    assert f"{title}{today.year}</span>" in page
    assert 'data-calendar-prev' in page and 'data-calendar-next' in page
    assert 'data-calendar-close' in page
    assert f'<span class="cal-day cal-today">{today.day}</span>' in page
    assert ">ОК<" not in page and ">Отмена<" not in page
    for wd in ("пн", "вт", "ср", "чт", "пт", "сб", "вс"):
        assert f'<span class="cal-wd">{wd}</span>' in page


def test_balance_sums_all_transaction_types(auth_client):
    db = auth_client.app.state.db
    with db.connect() as conn:
        add_transaction(conn, 1, "income", 10000, date(2026, 12, 1), source="card")
        add_transaction(conn, 1, "expense", 3000, date(2026, 12, 2))
        add_transaction(conn, 1, "debit", 2000, date(2026, 12, 3))
        assert balance(conn, 1) == 5000


def _add_upcoming(auth_client, add_payment, offset_days, amount):
    today = date.today()
    target = today + timedelta(days=offset_days)
    day = min(target.day, 28)
    add_payment(auth_client, day, amount)
    return effective_date(target.year, target.month, day)


def test_main_screen_zero_balance_no_payments(auth_client):
    page = auth_client.get("/").text
    assert '<p class="balance-value" style="color: hsl(142, 60%, 52%)">0</p>' in page
    assert "frame-ok" in page
    assert "Константных платежей пока нет" in page


def test_main_screen_zero_balance_with_upcoming(auth_client, add_payment):
    occ = _add_upcoming(auth_client, add_payment, 2, 1000)
    page = auth_client.get("/").text
    assert "frame-bad" in page
    label = f"{occ.day} {RU_MONTHS[occ.month - 1]}"
    assert (label, "1 000") in debit_lines(page)
    assert "color: hsl(0, 68%, 52%)" in page


def test_main_screen_positive_green(auth_client, add_payment):
    auth_client.post("/add", data={"amount": "29400"})
    occ = _add_upcoming(auth_client, add_payment, 3, 1000)
    page = auth_client.get("/").text
    assert ">29 400</p>" in page
    assert "frame-ok" in page
    label = f"{occ.day} {RU_MONTHS[occ.month - 1]}"
    assert (label, "1 000") in debit_lines(page)


def test_main_screen_negative_debt(auth_client, add_payment):
    auth_client.post("/add", data={"amount": "5000"})
    auth_client.post("/minus", data={"amount": "7000"})
    page = auth_client.get("/").text
    assert "frame-debt" in page
    assert ">- 2 000</p>" in page
    assert "Задолженность" in page


def test_upcoming_uncovered_red(auth_client, add_payment):
    occ = _add_upcoming(auth_client, add_payment, 3, 15600)
    page = auth_client.get("/").text
    label = f"{occ.day} {RU_MONTHS[occ.month - 1]}"
    assert (label, "15 600") in debit_lines(page)
    assert "color: hsl(0, 68%, 52%)" in page


def test_upcoming_covered_green(auth_client, add_payment):
    auth_client.post("/add", data={"amount": "30000"})
    occ = _add_upcoming(auth_client, add_payment, 3, 15600)
    page = auth_client.get("/").text
    label = f"{occ.day} {RU_MONTHS[occ.month - 1]}"
    assert (label, "15 600") in debit_lines(page)
    assert "color: hsl(142, 60%, 52%)" in page


def test_debit_column_shows_multiple_payments(auth_client, add_payment):
    first = _add_upcoming(auth_client, add_payment, 1, 1000)
    second = _add_upcoming(auth_client, add_payment, 4, 2000)
    page = auth_client.get("/").text
    lines = debit_lines(page)
    first_line = (f"{first.day} {RU_MONTHS[first.month - 1]}", "1 000")
    second_line = (f"{second.day} {RU_MONTHS[second.month - 1]}", "2 000")
    assert first_line in lines
    assert second_line in lines
    assert lines.index(first_line) < lines.index(second_line)


def test_debit_column_groups_same_day(auth_client, add_payment):
    today = date.today()
    target = today + timedelta(days=3)
    day = min(target.day, 28)
    occ = effective_date(target.year, target.month, day)
    add_payment(auth_client, day, 1000)
    add_payment(auth_client, day, 1500)
    add_payment(auth_client, day, 3000)
    page = auth_client.get("/").text
    lines = debit_lines(page)
    label = f"{occ.day} {RU_MONTHS[occ.month - 1]}"
    assert lines.count((label, "5 500")) == 1
    assert (label, "1 000") not in lines
    assert (label, "1 500") not in lines


def test_main_auto_income_covers_upcoming_payment(auth_client, add_payment):
    today = date.today()
    income_day = (today + timedelta(days=2)).day
    pay_target = today + timedelta(days=5)
    pay_day = min(pay_target.day, 28)
    occ = effective_date(pay_target.year, pay_target.month, pay_day)
    if occ <= today:
        import pytest

        pytest.skip("ambiguous dates around month boundary")
    resp = auth_client.post(
        "/auto-income",
        data={
            "name": "salary",
            "amount": "25000",
            "source_id": "",
            "schedule_mode": "month",
            "day": str(income_day),
        },
        follow_redirects=False,
    )
    assert resp.status_code == 303
    add_payment(auth_client, pay_day, 1500)
    page = auth_client.get("/").text
    line = (f"{occ.day} {RU_MONTHS[occ.month - 1]}", "1 500")
    lines = debit_lines(page)
    assert line in lines
    assert 'style="color: hsl(142, 60%, 52%)"' in page
    assert preview_color(page, line) == "hsl(142, 60%, 52%)"


def preview_color(page, line):
    label, amount = line
    match = re.search(
        r'<p class="debit-line" style="color: ([^"]+)"><span class="debit-date">'
        + re.escape(label)
        + r'</span><span class="debit-sum">- '
        + re.escape(amount)
        + r"</span></p>",
        page,
    )
    return match.group(1) if match else None


def test_debit_column_has_no_ruble_sign(auth_client, add_payment):
    _add_upcoming(auth_client, add_payment, 2, 83400)
    page = auth_client.get("/").text
    assert ">83 400 ₽<" not in page
    assert any(amount == "83 400" for _, amount in debit_lines(page))


def test_debit_column_respects_forecast_weeks(auth_client, add_payment):
    import pytest

    auth_client.post(
        "/settings/profile",
        data={
            "forecast_weeks": "1",
            "language": "ru",
            "timezone": "Europe/Moscow",
            "theme": "dark",
            "theme_day_from": "07:00",
            "theme_day_to": "21:30",
        },
        follow_redirects=False,
    )
    near = _add_upcoming(auth_client, add_payment, 1, 1000)
    far = _add_upcoming(auth_client, add_payment, 10, 3000)
    if near == far or near < date.today():
        pytest.skip("ambiguous dates around month boundary")
    page = auth_client.get("/").text
    lines = debit_lines(page)
    assert (f"{near.day} {RU_MONTHS[near.month - 1]}", "1 000") in lines
    assert (f"{far.day} {RU_MONTHS[far.month - 1]}", "3 000") not in lines


def test_debit_column_retro_protected(auth_client, add_payment):
    import pytest

    today = date.today()
    if today.day < 2:
        pytest.skip("needs yesterday within the same month")
    add_payment(auth_client, today.day - 1, 9999)
    page = auth_client.get("/").text
    assert "9 999" not in page
